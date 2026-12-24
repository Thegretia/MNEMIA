"""Actions humaines sur le registre des modèles, en ligne de commande.

Sous-commandes :

- ``lister`` affiche la version active et l'historique ;
- ``inscrire-publiee`` copie une version de ``modeles_publies/`` dans le dossier privé des modèles et l'inscrit
  comme candidate : c'est l'étape qui permet, depuis un clone neuf, de la promouvoir puis d'ouvrir le test scellé ;
- ``promouvoir-initiale`` active la première version quand aucune n'est
  active : il n'existe alors aucune version à battre, la porte se limite à la
  validation nominative ;
- ``promouvoir`` active un candidat à partir d'une décision de porte écrite
  par ``porte_de_promotion`` dans un fichier JSON ;
- ``retour-arriere`` réactive la version précédente.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from commun.config import charger_configuration
from commun.fichiers_json import lire_json
from integration_recette.boucle_controlee.registre import enregistrer_candidat, lire, promouvoir, retour_arriere
from integration_recette.version_publiee import RACINE_PUBLIEE, fichiers_de_poids, verifier


def inscrire_publiee(chemin: Path, version: str, dossier_modeles: Path, racine: Path = RACINE_PUBLIEE) -> list[str]:
    """Contrôle les empreintes de la version publiée, copie ses poids et l'inscrit comme candidate ; ne promeut rien."""
    entree = verifier(version, racine)
    copies = []
    for relatif in fichiers_de_poids(entree["composants"]):
        cible = dossier_modeles / relatif
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(racine / relatif, cible)
        copies.append(relatif)
    enregistrer_candidat(chemin, version, entree["composants"], entree.get("metriques", {}))
    return copies


def promouvoir_initiale(chemin: Path, version: str, valide_par: str) -> None:
    if lire(chemin)["actif"] is not None:
        raise PermissionError("une version est déjà active : utiliser la porte de promotion")
    porte = {"autorisee": True, "motif": "première version, aucune version active à battre"}
    promouvoir(chemin, version, valide_par, porte)


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sous = analyseur.add_subparsers(dest="action", required=True)
    sous.add_parser("lister")
    inscription = sous.add_parser("inscrire-publiee")
    inscription.add_argument("--version", required=True)
    initiale = sous.add_parser("promouvoir-initiale")
    initiale.add_argument("--version", required=True)
    initiale.add_argument("--valide-par", required=True)
    promotion = sous.add_parser("promouvoir")
    promotion.add_argument("--version", required=True)
    promotion.add_argument("--valide-par", required=True)
    promotion.add_argument("--porte", type=Path, required=True, help="décision écrite par porte_de_promotion")
    retour = sous.add_parser("retour-arriere")
    retour.add_argument("--valide-par", required=True)
    retour.add_argument("--raison", required=True)
    arguments = analyseur.parse_args()

    config = charger_configuration()
    chemin = config.chemin_boucle("registre")
    if arguments.action == "lister":
        print(json.dumps(lire(chemin), ensure_ascii=False, indent=2))
    elif arguments.action == "inscrire-publiee":
        copies = inscrire_publiee(chemin, arguments.version, config.chemin("modeles"))
        print(f"{arguments.version} inscrite comme candidate, {len(copies)} fichier(s) de poids copiés ; reste la promotion nominative")
    elif arguments.action == "promouvoir-initiale":
        promouvoir_initiale(chemin, arguments.version, arguments.valide_par)
    elif arguments.action == "promouvoir":
        promouvoir(chemin, arguments.version, arguments.valide_par, dict(lire_json(arguments.porte)))
    else:
        print(retour_arriere(chemin, arguments.valide_par, arguments.raison))


if __name__ == "__main__":
    main()
