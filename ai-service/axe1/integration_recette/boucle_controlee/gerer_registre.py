"""Actions humaines sur le registre des modèles, en ligne de commande.

Sous-commandes :

- ``lister`` affiche la version active et l'historique ;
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
from pathlib import Path

from commun.config import charger_configuration
from commun.fichiers_json import lire_json
from integration_recette.boucle_controlee.registre import lire, promouvoir, retour_arriere


def promouvoir_initiale(chemin: Path, version: str, valide_par: str) -> None:
    if lire(chemin)["actif"] is not None:
        raise PermissionError("une version est déjà active : utiliser la porte de promotion")
    porte = {"autorisee": True, "motif": "première version, aucune version active à battre"}
    promouvoir(chemin, version, valide_par, porte)


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sous = analyseur.add_subparsers(dest="action", required=True)
    sous.add_parser("lister")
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

    chemin = charger_configuration().chemin_boucle("registre")
    if arguments.action == "lister":
        print(json.dumps(lire(chemin), ensure_ascii=False, indent=2))
    elif arguments.action == "promouvoir-initiale":
        promouvoir_initiale(chemin, arguments.version, arguments.valide_par)
    elif arguments.action == "promouvoir":
        promouvoir(chemin, arguments.version, arguments.valide_par, dict(lire_json(arguments.porte)))
    else:
        print(retour_arriere(chemin, arguments.valide_par, arguments.raison))


if __name__ == "__main__":
    main()
