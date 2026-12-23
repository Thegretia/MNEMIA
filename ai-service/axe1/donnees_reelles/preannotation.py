"""Passe la version figée sur les vrais mémoires et prépare la feuille d'annotation.

Usage : ``python -m donnees_reelles.preannotation --source <dossier des PDF> --prive <dossier privé> --version v1.1.0``.

La feuille d'annotation ne montre aucune prédiction : l'annotateur saisit
la vérité sans être influencé par la sortie du modèle. Les prédictions,
qui contiennent des noms, restent dans le dossier privé. Le lot scellé
n'alimente jamais la file de vérification.
"""

from __future__ import annotations

import argparse
import csv
import os
import platform
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import torch

from commun.config import Configuration, charger_configuration
from commun.fichiers_json import ecrire_json
from commun.journalisation import configurer_journal
from commun.statistiques import resumer
from donnees_reelles.inventaire import SORTIE_PUBLIQUE
from integration_recette.pipeline import charger_version, traiter_document

COLONNES_ANNOTATION = ["doc_id", "partie", "fichier", "est_memoire", "theme", "auteurs", "encadrants", "annee", "commentaire"]
journal = configurer_journal("preannotation_reelle")


def lire_manifeste(prive: Path) -> list[dict[str, str]]:
    with (prive / "manifeste_prive.csv").open(encoding="utf-8") as flux:
        return [ligne for ligne in csv.DictReader(flux) if ligne["representant"] == "oui"]


def processeur() -> str:
    """Modèle de processeur, pour situer les temps mesurés (Colab ne garantit pas la machine)."""
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for ligne in cpuinfo.read_text(encoding="utf-8").splitlines():
            if ligne.startswith("model name"):
                return ligne.split(":", 1)[1].strip()
    return platform.processor() or "inconnu"


def resume_temps(lignes: list[dict[str, Any]]) -> dict[str, Any]:
    par_document = resumer([r["temps_cpu_s"] for r in lignes])
    par_page_lue = resumer([r["temps_cpu_s"] / min(2, r["nb_pages"]) for r in lignes])
    return {
        "n_documents": par_document.n,
        "cpu_s_par_document": {
            "moyenne": par_document.moyenne,
            "ecart_type": par_document.ecart_type,
            "maximum": max(r["temps_cpu_s"] for r in lignes),
        },
        "cpu_s_par_page_lue": {"moyenne": par_page_lue.moyenne, "ic95": [par_page_lue.ic_bas, par_page_lue.ic_haut]},
    }


def preannoter(source: Path, prive: Path, config: Configuration, version: str) -> dict[str, Any]:
    torch.set_num_threads(1)
    modeles = charger_version(config, version)
    manifeste = lire_manifeste(prive)
    file = config.chemin_boucle("file_verification")
    sorties: list[dict[str, Any]] = []
    echecs: dict[str, int] = {}
    with tempfile.TemporaryDirectory() as dossier:
        for ligne in manifeste:
            alimenter = ligne["partie"] == "developpement"
            try:
                resultat = traiter_document(
                    ligne["doc_id"], source / ligne["fichier"], modeles, config, Path(dossier), file if alimenter else None
                )
            except Exception as erreur:  # un document en échec est compté, il n'arrête pas le lot
                echecs[type(erreur).__name__] = echecs.get(type(erreur).__name__, 0) + 1
                journal.warning("%s en échec : %s", ligne["doc_id"], type(erreur).__name__)
                continue
            resultat["partie"] = ligne["partie"]
            sorties.append(resultat)
            journal.info("%s traité en %.2f s CPU", ligne["doc_id"], resultat["temps_cpu_s"])
    ecrire_json(prive / "sorties" / f"predictions_{version}.json", {"version": version, "documents": sorties})
    annotation = prive / "annotation_a_remplir.csv"
    if not annotation.exists():
        with annotation.open("w", newline="", encoding="utf-8") as flux:
            ecrivain = csv.DictWriter(flux, fieldnames=COLONNES_ANNOTATION)
            ecrivain.writeheader()
            for ligne in manifeste:
                ecrivain.writerow({"doc_id": ligne["doc_id"], "partie": ligne["partie"], "fichier": ligne["fichier"]})
    labels = [s["prediction"]["classification"]["label_predit"] for s in sorties]
    return {
        "version": version,
        "processeur": processeur(),
        "coeurs": os.cpu_count(),
        "echecs": echecs,
        "labels_predits": {label: labels.count(label) for label in sorted(set(labels))},
        "par_type": {t: resume_temps([s for s in sorties if s["type_pdf"] == t]) for t in sorted({s["type_pdf"] for s in sorties})},
        "global": resume_temps(sorties),
        "documents_au_dela_de_30_s_par_page_lue": int(np.sum([s["temps_cpu_s"] / min(2, s["nb_pages"]) > 30 for s in sorties])),
    }


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--source", type=Path, required=True)
    analyseur.add_argument("--prive", type=Path, required=True)
    analyseur.add_argument("--version", default="v1.1.0")
    analyseur.add_argument("--publier", action="store_true", help="copie les temps anonymes dans resultats/donnees_reelles")
    arguments = analyseur.parse_args()
    resume = preannoter(arguments.source, arguments.prive, charger_configuration(), arguments.version)
    ecrire_json(arguments.prive / f"temps_{arguments.version}.json", resume)
    if arguments.publier:
        ecrire_json(SORTIE_PUBLIQUE / f"temps_{arguments.version}.json", resume)


if __name__ == "__main__":
    main()
