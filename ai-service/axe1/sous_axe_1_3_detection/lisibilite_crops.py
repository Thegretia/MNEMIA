"""Lisibilité des crops de zones pour les traitements aval (pli de validation).

Pour chaque mémoire du pli de validation, chaque zone est recadrée deux fois
(boîte vraie et boîte prédite par le détecteur retenu), puis lue par
Tesseract avec le prétraitement retenu. On compare le CER de la valeur
normalisée à la vérité : l'écart entre les deux mesure ce que la détection
coûte à l'OCR. Les PDF numériques sont traités comme des images pour isoler
la lisibilité du crop de l'extraction native.
"""

from __future__ import annotations

import argparse
from functools import partial
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from commun.metriques import taux_erreur_caracteres
from commun.statistiques import bootstrap_ic
from sous_axe_1_3_detection.detecteurs import meilleure_par_classe
from sous_axe_1_4_extraction.extraire import CHAMP_PAR_ZONE, ParametresExtraction, extraire_ocr
from sous_axe_1_4_extraction.ocr import MoteurTesseract

SEUIL_CER_LISIBLE = 0.10
journal = configurer_journal("lisibilite_crops")


def _moyenne_indices(valeurs: np.ndarray, indices: np.ndarray) -> float:
    return float(valeurs[indices].mean())


def _texte(valeur: str | list[str]) -> str:
    return "\n".join(valeur) if isinstance(valeur, list) else valeur


def _tache(
    arguments: tuple[str, str, list[dict[str, Any]], list[dict[str, Any]], dict[str, Any], ParametresExtraction],
) -> list[dict[str, Any]]:
    doc_id, chemin, vraies, predites, verite, parametres = arguments
    moteur = MoteurTesseract("fra", psm=6)
    lignes = []
    for origine, zones in (("boite_vraie", vraies), ("boite_predite", predites)):
        champs = extraire_ocr(Path(chemin), zones, moteur, parametres)
        for zone, champ in CHAMP_PAR_ZONE.items():
            lignes.append(
                {
                    "doc_id": doc_id,
                    "zone": zone,
                    "origine": origine,
                    "cer": taux_erreur_caracteres(_texte(verite[champ]), _texte(champs[champ]["valeur"])),
                }
            )
    return lignes


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--detecteur", required=True, help="nom des prédictions de validation (1.3)")
    arguments = analyseur.parse_args()
    config = charger_configuration()
    dossier_14 = RACINE_AXE1 / "resultats" / "1_4_extraction"
    parametres = ParametresExtraction(
        config.section("corpus")["dpi_rendu"],
        config.section("extraction")["dpi_ocr"],
        lire_json(dossier_14 / "marge_recadrage.json")["retenue"],
        lire_json(dossier_14 / "pretraitement_decision.json")["retenue"],
    )
    predictions = lire_json(RACINE_AXE1 / "resultats" / "1_3_detection" / f"predictions_validation_{arguments.detecteur}.json")
    documents = {d["doc_id"]: d for d in lire_json(config.chemin("manifeste"))["documents"]}
    annotations = {a["doc_id"]: a for a in lire_json(config.chemin("annotations"))["annotations"]}
    seuil = config.section("detection")["seuil_confiance"]
    taches = [
        (
            doc_id,
            str(config.racine_donnees / documents[doc_id]["fichier"]),
            annotations[doc_id]["boites"],
            meilleure_par_classe(boites, seuil),
            annotations[doc_id]["champs"],
            parametres,
        )
        for doc_id, boites in sorted(predictions.items())
    ]
    with Pool(4) as pool:
        lignes = [ligne for lot in pool.map(_tache, taches) for ligne in lot]
    for ligne in lignes:
        ligne["type_pdf"] = documents[ligne["doc_id"]]["type_pdf"]
    synthese: dict[str, Any] = {
        "detecteur": arguments.detecteur,
        "n_documents": len(taches),
        "seuil_cer_lisible": SEUIL_CER_LISIBLE,
        "zones": {},
    }
    for zone in CHAMP_PAR_ZONE:
        for origine in ("boite_vraie", "boite_predite"):
            for type_pdf in ("numerique", "scan"):
                cer = np.array([x["cer"] for x in lignes if x["zone"] == zone and x["origine"] == origine and x["type_pdf"] == type_pdf])
                if cer.size == 0:
                    continue
                synthese["zones"].setdefault(zone, {}).setdefault(origine, {})[type_pdf] = {
                    "n": int(cer.size),
                    "cer_moyen": float(cer.mean()),
                    "ic95_bootstrap": bootstrap_ic(partial(_moyenne_indices, cer), cer.size),
                    "part_lisible": float(np.mean(cer <= SEUIL_CER_LISIBLE)),
                }
    ecrire_json(RACINE_AXE1 / "resultats" / "1_3_detection" / "lisibilite_crops.json", synthese)
    journal.info("lisibilité des crops calculée sur %d documents", len(taches))


if __name__ == "__main__":
    main()
