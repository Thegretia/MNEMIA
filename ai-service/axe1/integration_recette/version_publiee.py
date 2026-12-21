"""Versions publiées dans le dépôt : manifeste, contrôle des empreintes, chargement sans registre.

Une version publiée vit dans ``modeles_publies/<version>/`` : les fichiers de
poids et un manifeste ``version.json`` qui décrit les composants exactement
comme une entrée du registre (classification, détection, extraction), avec
les chemins relatifs à ``modeles_publies/``. Le manifeste permet de lancer la
chaîne depuis un clone neuf, sans registre ni données privées.

Publier une version ne la promeut pas : la promotion reste une décision
humaine inscrite au registre (``boucle_controlee``). Le manifeste porte le nom
de la personne qui a fait la publication.

Usage :

``python -m integration_recette.version_publiee depuis-resultats --version v0.5.0 --paire regle --publie-par "Nom"``
``python -m integration_recette.version_publiee depuis-registre --version v1.0.0 --publie-par "Nom"``
``python -m integration_recette.version_publiee verifier --version v0.5.0``
"""

from __future__ import annotations

import argparse
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from commun.config import RACINE_AXE1, Configuration, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.hachage import sha256_fichier
from commun.journalisation import configurer_journal
from integration_recette.boucle_controlee.registre import lire

RACINE_PUBLIEE = RACINE_AXE1 / "modeles_publies"
NOM_MANIFESTE = "version.json"
RESULTATS = RACINE_AXE1 / "resultats"
FUSEAU = ZoneInfo("Africa/Douala")
journal = configurer_journal("version_publiee")


class ErreurVersionPubliee(RuntimeError):
    """Manifeste absent, incomplet ou fichier de poids non conforme."""


def chemin_manifeste(version: str, racine: Path = RACINE_PUBLIEE) -> Path:
    return racine / version / NOM_MANIFESTE


def versions_disponibles(racine: Path = RACINE_PUBLIEE) -> list[str]:
    """Versions publiées qui possèdent un manifeste, triées par nom."""
    if not racine.exists():
        return []
    return sorted(d.name for d in racine.iterdir() if (d / NOM_MANIFESTE).is_file())


def fichiers_de_poids(composants: dict[str, Any]) -> dict[str, str]:
    """Chemins relatifs à la racine publiée et empreintes attendues de tous les fichiers de poids."""
    attendus: dict[str, str] = {}
    classification = composants["classification"]
    for branche in ("image", "texte"):
        bloc = classification[branche]
        for nom, sha in bloc["empreintes"].items():
            attendus[f"{bloc['dossier']}/{nom}"] = sha
    detection = composants["detection"]
    if detection.get("methode") == "yolov8n":
        attendus[detection["poids"]] = detection["sha256"]
    return attendus


def verifier(version: str, racine: Path = RACINE_PUBLIEE) -> dict[str, Any]:
    """Contrôle la présence et l'empreinte de chaque fichier du manifeste ; lève une erreur au premier écart."""
    entree = lire_manifeste(version, racine)
    for relatif, attendu in fichiers_de_poids(entree["composants"]).items():
        chemin = racine / relatif
        if not chemin.is_file():
            raise ErreurVersionPubliee(f"{version} : fichier absent {relatif}")
        if sha256_fichier(chemin) != attendu:
            raise ErreurVersionPubliee(f"{version} : empreinte différente pour {relatif}")
    return entree


def lire_manifeste(version: str, racine: Path = RACINE_PUBLIEE) -> dict[str, Any]:
    """Entrée au format du registre : ``{"version": ..., "composants": ..., ...}``."""
    chemin = chemin_manifeste(version, racine)
    if not chemin.is_file():
        disponibles = ", ".join(versions_disponibles(racine)) or "aucune"
        raise ErreurVersionPubliee(f"version {version} non publiée (versions publiées : {disponibles})")
    manifeste = dict(lire_json(chemin))
    for cle in ("version", "composants"):
        if cle not in manifeste:
            raise ErreurVersionPubliee(f"{chemin.name} de {version} : clé {cle} absente")
    if manifeste["version"] != version:
        raise ErreurVersionPubliee(f"{chemin.name} : version {manifeste['version']} au lieu de {version}")
    return manifeste


def ecrire_manifeste(
    version: str, composants: dict[str, Any], metriques: dict[str, Any], publie_par: str, origine: str, racine: Path = RACINE_PUBLIEE
) -> Path:
    if not publie_par.strip():
        raise PermissionError("une publication exige le nom de la personne qui la fait")
    manifeste = {
        "version": version,
        "publie_le": datetime.now(FUSEAU).isoformat(timespec="seconds"),
        "publie_par": publie_par,
        "origine": origine,
        "composants": composants,
        "metriques": metriques,
    }
    chemin = chemin_manifeste(version, racine)
    ecrire_json(chemin, manifeste)
    return chemin


def composants_depuis_resultats(version: str, paire: str, resultats: Path = RESULTATS) -> tuple[dict[str, Any], dict[str, Any]]:
    """Reconstitue les composants d'une version figée à partir des résultats versionnés.

    Même assemblage que ``figer_version`` : branches et seuils de ``analyse_classification.json``,
    empreintes de ``empreintes_poids_<version>.json``, détection et extraction de ``version_<version>.json``.
    """
    analyse = lire_json(resultats / "1_2_classification" / "analyse_classification.json")
    empreintes = lire_json(resultats / "1_2_classification" / f"empreintes_poids_{version}.json")
    figee = lire_json(resultats / f"version_{version}.json")
    bloc = analyse["fusion"][paire]
    classification: dict[str, Any] = {
        "poids_image": bloc["poids_image"],
        "seuil": bloc["seuil"],
        "seuil_image_seule": bloc["seuil_image_seule"],
    }
    for branche in ("image", "texte"):
        nom = bloc[branche]
        classification[branche] = {"nom": nom, "dossier": f"{version}/classification/{nom}", "empreintes": empreintes[nom]}
    if "seuil_texte_seul" in bloc:
        classification["seuil_texte_seul"] = bloc["seuil_texte_seul"]
    composants = {"classification": classification, "detection": figee["detection"], "extraction": figee["extraction"]}
    metriques = {"fusion_hors_pli": bloc["hors_pli_au_seuil"], "fusion_seuil_imbrique": bloc["seuil_imbrique"]}
    return composants, metriques


def publier_depuis_registre(version: str, config: Configuration, publie_par: str, racine: Path = RACINE_PUBLIEE) -> Path:
    """Copie les poids d'une version du registre dans le dépôt et écrit son manifeste."""
    registre = lire(config.chemin_boucle("registre"))
    if version not in registre["versions"]:
        raise ErreurVersionPubliee(f"{version} absente du registre")
    entree = registre["versions"][version]
    composants = entree["composants"]
    source = config.chemin("modeles")
    for relatif, attendu in fichiers_de_poids(composants).items():
        origine = source / relatif
        if sha256_fichier(origine) != attendu:
            raise ErreurVersionPubliee(f"{relatif} : empreinte du registre différente du fichier")
        cible = racine / relatif
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origine, cible)
    return ecrire_manifeste(version, composants, entree.get("metriques", {}), publie_par, "registre", racine)


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sous = analyseur.add_subparsers(dest="commande", required=True)
    resultats = sous.add_parser("depuis-resultats", help="manifeste d'une version figée dont les poids sont déjà publiés")
    resultats.add_argument("--version", required=True)
    resultats.add_argument("--paire", choices=["regle", "plan"], default="regle")
    resultats.add_argument("--publie-par", required=True)
    registre = sous.add_parser("depuis-registre", help="copie les poids d'une version du registre et écrit son manifeste")
    registre.add_argument("--version", required=True)
    registre.add_argument("--publie-par", required=True)
    controle = sous.add_parser("verifier", help="contrôle les empreintes d'une version publiée")
    controle.add_argument("--version", required=True)
    arguments = analyseur.parse_args()
    if arguments.commande == "depuis-resultats":
        composants, metriques = composants_depuis_resultats(arguments.version, arguments.paire)
        chemin = ecrire_manifeste(arguments.version, composants, metriques, arguments.publie_par, f"resultats, paire {arguments.paire}")
        verifier(arguments.version)
        journal.info("manifeste écrit : %s", chemin)
    elif arguments.commande == "depuis-registre":
        chemin = publier_depuis_registre(arguments.version, charger_configuration(), arguments.publie_par)
        verifier(arguments.version)
        journal.info("version publiée : %s", chemin)
    else:
        verifier(arguments.version)
        journal.info("%s : tous les fichiers de poids sont conformes", arguments.version)


if __name__ == "__main__":
    main()
