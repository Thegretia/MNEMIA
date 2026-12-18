"""Erreur de caractères de Tesseract sur toutes les pages scannées du développement.

Complète le lot scanné lisible (``lot_lisible.py``) : les deux échantillons de
l'expérience de prétraitement ne mesurent que 133 pages sur 831. Ce script mesure les
pages restantes avec le même protocole (rendu au dpi OCR, Tesseract fra et psm de
``configs/axe1.yaml``, CER contre la transcription de vérité), pour « aucun » et pour
le prétraitement retenu (``resultats/1_4_extraction/pretraitement_decision.json``).
Le test scellé n'est jamais lu : seules les pages du développement sont mesurées.

    python -m sous_axe_1_1_corpus.mesure_cer_scans [--processus 8]

Sortie : ``resultats/1_1_corpus/cer_scans_developpement.csv`` (corpus synthétique,
aucune donnée personnelle). ``lot_lisible.py`` l'utilise pour les pages hors échantillons.
"""

from __future__ import annotations

import argparse
import csv
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import lire_json
from commun.journalisation import configurer_journal
from commun.metriques import taux_erreur_caracteres
from commun.pretraitement_image import VARIANTES
from sous_axe_1_1_corpus.scan import rendre_pages
from sous_axe_1_4_extraction.ocr import MoteurTesseract

FICHIER = RACINE_AXE1 / "resultats" / "1_1_corpus" / "cer_scans_developpement.csv"
DECISION = RACINE_AXE1 / "resultats" / "1_4_extraction" / "pretraitement_decision.json"
COLONNES = ["doc_id", "page", "variante", "cer", "confiance"]
journal = configurer_journal("mesure_cer_scans")


def _mesurer_document(arguments: tuple[str, str, list[str], list[str], int, int]) -> list[dict[str, Any]]:
    doc_id, chemin_pdf, verites, variantes, dpi, psm = arguments
    moteur = MoteurTesseract("fra", psm)
    lignes = []
    for numero, image in enumerate(rendre_pages(Path(chemin_pdf), dpi), start=1):
        tableau = np.asarray(image)
        for nom in variantes:
            resultat = moteur.reconnaitre(VARIANTES[nom](tableau))
            lignes.append(
                {
                    "doc_id": doc_id,
                    "page": numero,
                    "variante": nom,
                    "cer": round(taux_erreur_caracteres(verites[numero - 1], resultat.texte), 5),
                    "confiance": round(resultat.confiance_moyenne, 4),
                }
            )
    return lignes


def taches() -> list[tuple[str, str, list[str], list[str], int, int]]:
    config = charger_configuration()
    extraction = config.section("extraction")
    retenue = lire_json(DECISION)["retenue"]
    variantes = ["aucun"] if retenue == "aucun" else ["aucun", retenue]
    documents = lire_json(config.chemin("manifeste"), schema="documents")["documents"]
    developpement = set(lire_json(config.chemin("decoupages") / "decoupage.json")["developpement"])
    resultat = []
    for d in sorted(documents, key=lambda d: d["doc_id"]):
        if d["type_pdf"] != "scan" or d["doc_id"] not in developpement:
            continue
        verites = [p["texte"] for p in lire_json(config.chemin("transcriptions") / f"{d['doc_id']}.json")["pages"]]
        resultat.append(
            (d["doc_id"], str(config.racine_donnees / d["fichier"]), verites, variantes, extraction["dpi_ocr"], extraction["psm_tesseract"])
        )
    return resultat


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--processus", type=int, default=4)
    parser.add_argument("--sortie", type=Path, default=FICHIER)
    arguments = parser.parse_args()
    liste = taches()
    journal.info("%d documents scannés du développement", len(liste))
    with Pool(arguments.processus) as pool:
        lignes = [ligne for lot in pool.map(_mesurer_document, liste) for ligne in lot]
    lignes.sort(key=lambda ligne: (ligne["doc_id"], ligne["page"], ligne["variante"]))
    with arguments.sortie.open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=COLONNES)
        ecrivain.writeheader()
        ecrivain.writerows(lignes)
    journal.info("%d mesures écrites dans %s", len(lignes), arguments.sortie)


if __name__ == "__main__":
    main()
