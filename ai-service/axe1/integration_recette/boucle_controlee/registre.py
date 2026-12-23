"""Registre des versions de modèles : candidat, promotion sous condition, retour arrière.

Aucune version ne devient active sans décision humaine nominative et sans
avoir battu la version active sur le jeu de référence figé et sur le jeu de
régression (voir promotion.py). Toutes les actions sont historisées.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from commun.fichiers_json import ecrire_json, lire_json

FUSEAU = ZoneInfo("Africa/Douala")


def _maintenant() -> str:
    return datetime.now(FUSEAU).isoformat(timespec="seconds")


@contextmanager
def _verrou(chemin: Path) -> Iterator[None]:
    """Verrou exclusif sur un fichier voisin du registre : lire, modifier, écrire se font d'un seul bloc.

    Sans lui, deux promotions ou inscriptions simultanées lisent le même registre et la seconde écrase la première.
    """
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.with_name(chemin.name + ".lock").open("a+b") as fichier:
        try:
            import fcntl

            fcntl.flock(fichier, fcntl.LOCK_EX)
            deverrouiller = lambda: fcntl.flock(fichier, fcntl.LOCK_UN)  # noqa: E731
        except ImportError:  # Windows
            import msvcrt

            fichier.seek(0)
            msvcrt.locking(fichier.fileno(), msvcrt.LK_LOCK, 1)  # type: ignore[attr-defined]
            deverrouiller = lambda: msvcrt.locking(fichier.fileno(), msvcrt.LK_UNLCK, 1)  # type: ignore[attr-defined] # noqa: E731
        try:
            yield
        finally:
            deverrouiller()


def lire(chemin: Path) -> dict[str, Any]:
    if chemin.exists():
        return dict(lire_json(chemin))
    return {"actif": None, "versions": {}, "historique": []}


def enregistrer_candidat(chemin: Path, version: str, composants: dict[str, Any], metriques: dict[str, Any]) -> None:
    with _verrou(chemin):
        registre = lire(chemin)
        if version in registre["versions"] and registre["versions"][version]["statut"] != "candidat":
            raise ValueError(f"{version} existe déjà avec le statut {registre['versions'][version]['statut']}")
        registre["versions"][version] = {"cree_le": _maintenant(), "statut": "candidat", "composants": composants, "metriques": metriques}
        registre["historique"].append({"date": _maintenant(), "action": "candidat", "version": version})
        ecrire_json(chemin, registre)


def promouvoir(
    chemin: Path, version: str, valide_par: str, decision_porte: dict[str, Any], *, sans_version_active: bool = False
) -> None:
    """Active une version candidate si la porte de promotion l'autorise et qu'une personne l'a validée.

    ``sans_version_active`` : la vérification « aucune version active » se fait sous le verrou, au même moment que
    l'écriture (première promotion).
    """
    if not valide_par.strip():
        raise PermissionError("une promotion exige le nom de la personne qui la valide")
    if not decision_porte.get("autorisee", False):
        raise PermissionError(f"porte de promotion fermée : {decision_porte.get('motif', 'motif absent')}")
    with _verrou(chemin):
        registre = lire(chemin)
        if sans_version_active and registre["actif"] is not None:
            raise PermissionError("une version est déjà active : utiliser la porte de promotion")
        if version not in registre["versions"]:
            raise KeyError(version)
        precedente = registre["actif"]
        if precedente:
            registre["versions"][precedente]["statut"] = "retire"
        registre["versions"][version]["statut"] = "actif"
        registre["actif"] = version
        registre["historique"].append(
            {
                "date": _maintenant(),
                "action": "promotion",
                "version": version,
                "precedente": precedente,
                "valide_par": valide_par,
                "porte": decision_porte,
            }
        )
        ecrire_json(chemin, registre)


def _pile_des_versions_actives(registre: dict[str, Any]) -> list[str]:
    """Versions successivement actives, reconstituées depuis l'historique : une promotion empile, un retour dépile."""
    pile: list[str] = []
    for evenement in registre["historique"]:
        if evenement["action"] == "promotion":
            pile.append(evenement["version"])
        elif evenement["action"] == "retour_arriere" and pile:
            pile.pop()
    return pile


def retour_arriere(chemin: Path, valide_par: str, raison: str) -> str:
    """Réactive la version active juste avant l'actuelle ; renvoie la version réactivée.

    Un second retour arrière remonte encore d'un cran (il ne ré-applique pas le premier) et s'arrête, avec une
    erreur, quand il n'y a plus de version antérieure.
    """
    with _verrou(chemin):
        registre = lire(chemin)
        pile = _pile_des_versions_actives(registre)
        if len(pile) < 2:
            raise RuntimeError("aucune version antérieure à réactiver")
        if registre["actif"] != pile[-1]:
            raise RuntimeError("registre incohérent : la version active ne correspond pas à l'historique")
        actuelle, precedente = pile[-1], pile[-2]
        registre["versions"][actuelle]["statut"] = "retire"
        registre["versions"][precedente]["statut"] = "actif"
        registre["actif"] = precedente
        registre["historique"].append(
            {
                "date": _maintenant(),
                "action": "retour_arriere",
                "version": precedente,
                "depuis": actuelle,
                "valide_par": valide_par,
                "raison": raison,
            }
        )
        ecrire_json(chemin, registre)
        return str(precedente)


def version_active(chemin: Path) -> dict[str, Any]:
    registre = lire(chemin)
    if not registre["actif"]:
        raise RuntimeError("aucune version active dans le registre")
    return {"version": registre["actif"], **registre["versions"][registre["actif"]]}
