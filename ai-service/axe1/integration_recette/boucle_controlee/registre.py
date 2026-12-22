"""Registre des versions de modèles : candidat, promotion sous condition, retour arrière.

Aucune version ne devient active sans décision humaine nominative et sans
avoir battu la version active sur le jeu de référence figé et sur le jeu de
régression (voir promotion.py). Toutes les actions sont historisées.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from commun.fichiers_json import ecrire_json, lire_json

FUSEAU = ZoneInfo("Africa/Douala")


def _maintenant() -> str:
    return datetime.now(FUSEAU).isoformat(timespec="seconds")


def lire(chemin: Path) -> dict[str, Any]:
    if chemin.exists():
        return dict(lire_json(chemin))
    return {"actif": None, "versions": {}, "historique": []}


def enregistrer_candidat(chemin: Path, version: str, composants: dict[str, Any], metriques: dict[str, Any]) -> None:
    registre = lire(chemin)
    if version in registre["versions"] and registre["versions"][version]["statut"] != "candidat":
        raise ValueError(f"{version} existe déjà avec le statut {registre['versions'][version]['statut']}")
    registre["versions"][version] = {"cree_le": _maintenant(), "statut": "candidat", "composants": composants, "metriques": metriques}
    registre["historique"].append({"date": _maintenant(), "action": "candidat", "version": version})
    ecrire_json(chemin, registre)


def promouvoir(chemin: Path, version: str, valide_par: str, decision_porte: dict[str, Any]) -> None:
    """Active une version candidate si la porte de promotion l'autorise et qu'une personne l'a validée."""
    if not valide_par.strip():
        raise PermissionError("une promotion exige le nom de la personne qui la valide")
    if not decision_porte.get("autorisee", False):
        raise PermissionError(f"porte de promotion fermée : {decision_porte.get('motif', 'motif absent')}")
    registre = lire(chemin)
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


def retour_arriere(chemin: Path, valide_par: str, raison: str) -> str:
    """Réactive la dernière version promue avant la version active ; renvoie la version réactivée."""
    registre = lire(chemin)
    promotions = [h for h in registre["historique"] if h["action"] == "promotion"]
    if len(promotions) < 1 or not promotions[-1].get("precedente"):
        raise RuntimeError("aucune version antérieure à réactiver")
    actuelle, precedente = registre["actif"], promotions[-1]["precedente"]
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
