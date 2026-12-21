"""Jeu de démonstration : quelques PDF synthétiques pour lancer la commande unique depuis un clone neuf.

Le jeu reprend le générateur du corpus (contenu, rendu numérique, simulation de
scan) avec une graine distincte de celle du corpus, et numérote les documents
dans la plage réservée aux démonstrations (``MNM-300001`` et suivants). Il
mélange mémoires et autres documents, PDF numériques et scans simulés. Aucun
document du corpus de développement ni du test scellé n'y figure.

La vérité terrain (label et champs) est écrite à côté des PDF, dans
``verite_demonstration.json`` : la démonstration peut ainsi montrer les
erreurs de la chaîne, sans servir à aucun réglage.

Usage : ``python -m integration_recette.jeu_demonstration --sortie demo/pdf --nombre 8``.
"""

from __future__ import annotations

import argparse
import random
import shutil
import tempfile
from pathlib import Path
from typing import Any

from commun.config import charger_configuration
from commun.corpus import PLAGE_DEMO, doc_id_de_numero
from commun.fichiers_json import ecrire_json
from commun.journalisation import configurer_journal
from sous_axe_1_1_corpus.contenu import generer_contenu
from sous_axe_1_1_corpus.rendu_pdf import construire_pdf_numerique
from sous_axe_1_1_corpus.scan import ParametresDegradation, construire_pdf_scan

# Graine propre à la démonstration : différente de la graine globale du corpus (20261216).
GRAINE_DEMONSTRATION = 20261220
NOM_VERITE = "verite_demonstration.json"
journal = configurer_journal("jeu_demonstration")


def plan_demonstration(nombre: int) -> list[tuple[str, bool]]:
    """Alterne mémoire et autre, puis numérique et scan : (label, est_scan) pour chaque document."""
    if nombre < 1 or nombre > PLAGE_DEMO[1] - PLAGE_DEMO[0] + 1:
        raise ValueError(f"nombre de documents hors bornes : {nombre}")
    combinaisons = [("memoire", False), ("autre", False), ("memoire", True), ("autre", True)]
    return [combinaisons[i % len(combinaisons)] for i in range(nombre)]


def generer(sortie: Path, nombre: int, graine: int = GRAINE_DEMONSTRATION) -> list[dict[str, Any]]:
    """Écrit ``nombre`` PDF dans ``sortie`` et renvoie la vérité terrain de chacun."""
    config = charger_configuration()
    c = config.section("corpus")
    sortie.mkdir(parents=True, exist_ok=True)
    verite: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as dossier:
        for rang, (label, est_scan) in enumerate(plan_demonstration(nombre)):
            doc_id = doc_id_de_numero(PLAGE_DEMO[0] + rang)
            graine_doc = graine * 1000 + rang
            generateur = random.Random(graine_doc)
            contenu = generer_contenu(label, generateur, (c["annees"][0], c["annees"][1]), c["proportion_resume"])
            nb_pages = generateur.randint(c["pages_min"], c["pages_max"])
            numerique = Path(dossier) / f"{doc_id}.pdf"
            construire_pdf_numerique(contenu, numerique, nb_pages, generateur)
            final = sortie / f"{doc_id}.pdf"
            if est_scan:
                construire_pdf_scan(numerique, final, c["dpi_scan"], ParametresDegradation.tirer(generateur), graine_doc)
            else:
                shutil.copyfile(numerique, final)
            memoire = label == "memoire"
            verite.append(
                {
                    "doc_id": doc_id,
                    "label": label,
                    "type_pdf": "scan" if est_scan else "numerique",
                    "champs": {
                        "theme": contenu.theme if memoire else "",
                        "auteurs": contenu.auteurs if memoire else [],
                        "encadrants": contenu.encadrants if memoire else [],
                        "annee": str(contenu.annee) if memoire else "",
                    },
                }
            )
    ecrire_json(sortie / NOM_VERITE, {"synthetique": True, "graine": graine, "documents": verite})
    return verite


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--sortie", type=Path, required=True)
    analyseur.add_argument("--nombre", type=int, default=8)
    arguments = analyseur.parse_args()
    verite = generer(arguments.sortie, arguments.nombre)
    memoires = sum(d["label"] == "memoire" for d in verite)
    journal.info("%d PDF écrits dans %s (%d mémoires, %d autres)", len(verite), arguments.sortie, memoires, len(verite) - memoires)


if __name__ == "__main__":
    main()
