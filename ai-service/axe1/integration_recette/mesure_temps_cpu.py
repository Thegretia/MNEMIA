"""Mesure de l'objectif O5 : temps CPU par page du pipeline complet, sans GPU.

Le pipeline est exécuté sur les documents du pli de validation avec
CUDA masqué et un seul fil PyTorch ; le temps CPU compte le processus et ses
sous-processus (Tesseract). Le profil par étape indique où passe le temps.
"""

from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path

import numpy as np

os.environ["CUDA_VISIBLE_DEVICES"] = ""

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from commun.statistiques import resumer
from donnees_reelles.preannotation import processeur
from integration_recette.pipeline import executer

journal = configurer_journal("mesure_o5")


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--version", required=True)
    analyseur.add_argument(
        "--suffixe", default="", help="suffixe des fichiers de sortie, pour mesurer une autre version sans écraser la mesure de référence"
    )
    arguments = analyseur.parse_args()
    config = charger_configuration()
    decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")
    chemins = [config.chemin("pdf") / f"{doc_id}.pdf" for doc_id in decoupage["validation"]]
    with tempfile.TemporaryDirectory() as dossier:
        temps = executer(chemins, Path(dossier), config, arguments.version, alimenter_file=False)["temps"]
    synthese: dict[str, object] = {
        "version": arguments.version,
        "n_documents": len(temps),
        "processeurs_logiques": os.cpu_count(),
        "processeur": processeur(),
    }
    for type_pdf in ("numerique", "scan"):
        sous = [t for t in temps if t["type_pdf"] == type_pdf]
        par_page = [t["temps_cpu_s"] / t["nb_pages"] for t in sous]
        etapes = {
            e: resumer([t["etapes_cpu_s"].get(e, 0.0) for t in sous]).__dict__
            for e in ("ingestion", "classification", "detection", "extraction")
        }
        synthese[type_pdf] = {
            "n": len(sous),
            "s_par_page": resumer(par_page).__dict__,
            "s_par_page_max": float(np.max(par_page)),
            "s_par_document_par_etape": etapes,
        }
    tous = [t["temps_cpu_s"] / t["nb_pages"] for t in temps]
    global_s = resumer(tous)
    synthese["global_s_par_page"] = global_s.__dict__
    synthese["global_s_par_page_max"] = float(np.max(tous))
    # La chaîne ne lit que deux pages : le temps par document borne le temps par page lue.
    par_document = resumer([t["temps_cpu_s"] for t in temps])
    synthese["global_s_par_document"] = par_document.__dict__
    synthese["global_s_par_document_max"] = float(max(t["temps_cpu_s"] for t in temps))
    synthese["objectif_s_par_page"] = config.section("extraction")["temps_cible_s_par_page"]
    ecrire_json(RACINE_AXE1 / "resultats" / "recette" / f"mesure_o5_validation{arguments.suffixe}.json", synthese)
    ecrire_json(RACINE_AXE1 / "resultats" / "recette" / f"mesure_o5_par_document{arguments.suffixe}.json", temps)
    journal.info("O5 : %.3f s CPU par page en moyenne, maximum %.3f s", global_s.moyenne, float(np.max(tous)))


if __name__ == "__main__":
    main()
