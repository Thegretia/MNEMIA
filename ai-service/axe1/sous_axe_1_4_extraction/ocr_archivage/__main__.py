"""Commandes : inventaire d'un dossier, lecture d'une page."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .configuration import charger_configuration
from .inventaire import ecrire_csv, inventorier_dossier
from .moteur_ocr import lire_page, version_moteur
from .pretraitement import charger_page, pretraiter_page


def main() -> None:
    analyseur = argparse.ArgumentParser(prog="ocr_archivage")
    analyseur.add_argument("--configuration", type=Path, required=True)
    sous_commandes = analyseur.add_subparsers(dest="commande", required=True)

    inventaire = sous_commandes.add_parser("inventaire")
    inventaire.add_argument("dossier", type=Path)
    inventaire.add_argument("sortie", type=Path)

    lecture = sous_commandes.add_parser("lire")
    lecture.add_argument("fichier", type=Path)
    lecture.add_argument("--page", type=int, default=1, help="numéro de page, à partir de 1")

    arguments = analyseur.parse_args()
    configuration = charger_configuration(arguments.configuration)

    if arguments.commande == "inventaire":
        ecrire_csv(inventorier_dossier(arguments.dossier, configuration), arguments.sortie)
        return

    image = charger_page(arguments.fichier, arguments.page - 1, configuration.dpi_rendu)
    preparation = pretraiter_page(image, configuration)
    resultat = lire_page(preparation.image, configuration)
    print(
        json.dumps(
            {
                "moteur": f"tesseract {version_moteur()}",
                "rotation_degres": preparation.rotation_degres,
                "inclinaison_degres": preparation.inclinaison_degres,
                "polarite_inversee": preparation.polarite_inversee,
                "confiance_moyenne": round(resultat.confiance_moyenne, 1),
                "duree_secondes": round(resultat.duree_secondes, 2),
                "nombre_mots": len(resultat.mots),
                "texte": resultat.texte,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
