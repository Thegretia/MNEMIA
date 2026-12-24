"""Comparaison appariée des règles figées (v1.0.0) et des règles des vraies couvertures (v1.1.0 et v1.2.0).

But : vérifier que les règles écrites pour les vraies pages ne dégradent pas le corpus synthétique du développement.
Les mémoires des cinq plis servent : aucune des deux variantes n'a de paramètre appris sur ces documents. Le test
scellé n'est jamais lu. Test de McNemar exact sur les champs appariés ; intervalle par bootstrap des documents.

Usage, depuis ``ai-service/axe1`` (``--poids-yolo`` ajoute la chaîne complète avec les poids privés) :
    python -m sous_axe_1_4_extraction.experience_couvertures_reelles --processus 2 [--poids-yolo best.pt --taille-image 960]
"""

from __future__ import annotations

import argparse
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

from commun.config import RACINE_AXE1, Configuration, charger_configuration
from commun.fichiers_json import ecrire_json
from commun.hachage import sha256_fichier
from commun.metriques import champ_exact
from commun.statistiques import bootstrap_ic, mcnemar_exact
from sous_axe_1_3_detection.detecteurs import DetecteurYOLO, HeuristiqueMiseEnPage, meilleure_par_classe
from sous_axe_1_3_detection.donnees_detection import charger_couvertures
from sous_axe_1_3_detection.experiences_detection import map_50
from sous_axe_1_3_detection.regles_couverture_reelle import (
    DetecteurCombine,
    DetecteurCouvertures,
    HeuristiqueCouvertures,
    HeuristiqueLibelles,
)
from sous_axe_1_4_extraction.experiences_extraction import CHAMPS_COUVERTURE, memoires_developpement
from sous_axe_1_4_extraction.extraire import ParametresExtraction, extraire_document
from sous_axe_1_4_extraction.ocr import creer_moteur

SORTIE = RACINE_AXE1 / "resultats" / "1_4_extraction" / "couvertures_reelles_non_regression.json"
MARGE, PRETRAITEMENT = 0.005, "fond"
Tache = tuple[dict[str, Any], list[dict[str, Any]], str]


def _extraire(tache: Tache) -> dict[str, Any]:
    document, zones, regles = tache
    config = charger_configuration()
    e = config.section("extraction")
    moteur = creer_moteur("tesseract", e["langue_tesseract"], e["psm_tesseract"], tuple(e["langues_easyocr"]))
    p = ParametresExtraction(config.section("corpus")["dpi_rendu"], e["dpi_ocr"], MARGE, PRETRAITEMENT, e["pages_max_resume"], regles)
    return extraire_document(document, config.racine_donnees, zones, moteur, p)


def mesurer(
    detecteur: Any, regles: str, documents: list[dict[str, Any]], couvertures: dict[str, Any], verites: dict[str, Any], processus: int
) -> tuple[np.ndarray, dict[str, Any]]:
    """Matrice documents x champs de couverture exacts, et bilan agrégé."""
    predictions = {d["doc_id"]: meilleure_par_classe(detecteur.predire(couvertures[d["doc_id"]]), 0.25) for d in documents}
    with Pool(processus) as pool:
        sorties = pool.map(_extraire, [(d, predictions[d["doc_id"]], regles) for d in documents])
    exact = np.array(
        [[champ_exact(verites[s["doc_id"]][c], s["champs"][c]["valeur"]) for c in CHAMPS_COUVERTURE] for s in sorties], dtype=float
    )
    map50, ap = map_50([couvertures[d["doc_id"]] for d in documents], predictions)
    bilan = {
        "detecteur": detecteur.nom,
        "regles": regles,
        "map50": round(map50, 4),
        "ap50_par_classe": {c: round(v, 4) for c, v in ap.items()},
        "champs_exacts": float(exact.mean()),
        "ic95_bootstrap_documents": bootstrap_ic(lambda idx: float(exact[idx].mean()), len(exact), graine=20261216),
        "champs_exacts_par_champ": {c: float(exact[:, j].mean()) for j, c in enumerate(CHAMPS_COUVERTURE)},
    }
    return exact, bilan


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--processus", type=int, default=2)
    analyseur.add_argument("--poids-yolo", type=Path)
    analyseur.add_argument("--taille-image", type=int, default=960)
    a = analyseur.parse_args(argv)
    config: Configuration = charger_configuration()
    documents, annotations, _ = memoires_developpement(config)
    couvertures = {c.doc_id: c for c in charger_couvertures(config)}
    verites = {i: x["champs"] for i, x in annotations.items()}
    dpi = config.section("corpus")["dpi_rendu"]
    variantes: dict[str, tuple[Any, str]] = {
        "v1.0.0": (HeuristiqueMiseEnPage(dpi), "figees"),
        "v1.1.0_sans_yolo": (HeuristiqueLibelles(dpi), "reelles"),
        "v1.2.0_sans_yolo": (HeuristiqueCouvertures(dpi), "couvertures"),
    }
    resultat: dict[str, Any] = {"jeu": "mémoires synthétiques du développement, 5 plis", "n_documents": len(documents), "variantes": {}}
    if a.poids_yolo:
        yolo = DetecteurYOLO(a.poids_yolo, a.taille_image)
        variantes["v1.1.0"] = (DetecteurCombine(HeuristiqueLibelles(dpi), yolo), "reelles")
        variantes["v1.2.0"] = (DetecteurCouvertures(HeuristiqueCouvertures(dpi), yolo), "couvertures")
        resultat["poids_yolo_sha256"] = sha256_fichier(a.poids_yolo)
    exacts = {}
    for nom, (detecteur, regles) in variantes.items():
        exacts[nom], resultat["variantes"][nom] = mesurer(detecteur, regles, documents, couvertures, verites, a.processus)
    resultat["n_champs"] = int(exacts["v1.0.0"].size)
    for nom in list(variantes)[1:]:
        seule, reference, p = mcnemar_exact(list(exacts[nom].flatten() > 0), list(exacts["v1.0.0"].flatten() > 0))
        resultat["variantes"][nom]["mcnemar_contre_v1.0.0"] = {"seule_exacte": seule, "seule_v1.0.0_exacte": reference, "p": p}
    ecrire_json(SORTIE, resultat)
    for nom, bilan in resultat["variantes"].items():
        print(nom, round(bilan["map50"], 3), round(bilan["champs_exacts"], 4), bilan.get("mcnemar_contre_v1.0.0", ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
