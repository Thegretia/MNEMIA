"""Expériences de l'extraction (règles 7 et 8) sur les mémoires du développement.

- ``marge`` : marge de recadrage, boîtes vraies, Tesseract ;
- ``moteurs`` : Tesseract contre EasyOCR sur les mémoires scannés, boîtes vraies ;
- ``bout_en_bout`` : détecteur, moteur et marge retenus sur le pli de validation,
  exactitude des cinq champs (objectif O3) et temps par page (objectif O5).
"""

from __future__ import annotations

import argparse
from multiprocessing import Pool
from typing import Any

import numpy as np

from commun.config import RACINE_AXE1, Configuration, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from commun.metriques import champ_exact, taux_erreur_caracteres
from commun.statistiques import bootstrap_ic, mcnemar_exact, resumer, wilcoxon_apparie
from sous_axe_1_4_extraction.extraire import ParametresExtraction, extraire_document
from sous_axe_1_4_extraction.ocr import creer_moteur

DOSSIER = RACINE_AXE1 / "resultats" / "1_4_extraction"
CHAMPS_COUVERTURE = ["theme", "auteurs", "encadrants", "annee"]
CHAMPS = [*CHAMPS_COUVERTURE, "resume"]
MARGES = [0.0, 0.005, 0.01]
journal = configurer_journal("experiences_extraction")


def memoires_developpement(config: Configuration) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, int]]:
    decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")
    documents = [d for d in lire_json(config.chemin("manifeste"), schema="documents")["documents"] if d["label"] == "memoire"]
    annotations = {a["doc_id"]: a for a in lire_json(config.chemin("annotations"), schema="annotations")["annotations"]}
    return documents, annotations, decoupage["plis"]


def parametres(config: Configuration, marge: float) -> ParametresExtraction:
    e = config.section("extraction")
    variante = lire_json(DOSSIER / "pretraitement_decision.json")["retenue"]
    return ParametresExtraction(config.section("corpus")["dpi_rendu"], e["dpi_ocr"], marge, variante)


def _tache(arguments: tuple[dict[str, Any], list[dict[str, Any]], str, float]) -> dict[str, Any]:
    document, zones, moteur, marge = arguments
    config = charger_configuration()
    e = config.section("extraction")
    psm = e["psm_tesseract"]
    return extraire_document(
        document,
        config.racine_donnees,
        zones,
        creer_moteur(moteur, e["langue_tesseract"], psm, tuple(e["langues_easyocr"])),
        parametres(config, marge),
    )


def exactitude(extraction: dict[str, Any], verite: dict[str, Any], champs: list[str]) -> dict[str, bool]:
    return {c: champ_exact(verite[c], extraction["champs"][c]["valeur"]) for c in champs}


def _texte(valeur: str | list[str]) -> str:
    return "\n".join(valeur) if isinstance(valeur, list) else valeur


def experience_marge(config: Configuration, processus: int) -> None:
    documents, annotations, _ = memoires_developpement(config)
    resultats: dict[str, Any] = {"n_documents": len(documents), "marges": {}}
    correct_par_marge: dict[float, list[bool]] = {}
    for marge in MARGES:
        with Pool(processus) as pool:
            sorties = pool.map(_tache, [(d, annotations[d["doc_id"]]["boites"], "tesseract", marge) for d in documents])
        correct = [v for s in sorties for v in exactitude(s, annotations[s["doc_id"]]["champs"], CHAMPS_COUVERTURE).values()]
        correct_par_marge[marge] = correct
        resultats["marges"][str(marge)] = {"exactitude": float(np.mean(correct)), "n_champs": len(correct)}
        journal.info("marge %s : exactitude %.3f", marge, np.mean(correct))
    meilleure = max(MARGES, key=lambda m: float(np.mean(correct_par_marge[m])))
    b, c, p = mcnemar_exact(correct_par_marge[meilleure], correct_par_marge[0.0])
    resultats["mcnemar_meilleure_contre_0"] = {"meilleure": meilleure, "seule_meilleure": b, "seule_0": c, "p": p}
    resultats["retenue"] = meilleure if p < 0.05 else 0.0
    ecrire_json(DOSSIER / "marge_recadrage.json", resultats)


def experience_moteurs(config: Configuration, processus: int) -> None:
    documents, annotations, _ = memoires_developpement(config)
    scans = [d for d in documents if d["type_pdf"] == "scan"]
    marge = lire_json(DOSSIER / "marge_recadrage.json")["retenue"]
    sorties_par_moteur: dict[str, list[dict[str, Any]]] = {}
    for moteur in ("tesseract", "easyocr"):
        # EasyOCR s'appuie sur les fils de PyTorch : un seul processus évite la sursouscription.
        n = processus if moteur == "tesseract" else 1
        taches = [(d, annotations[d["doc_id"]]["boites"], moteur, marge) for d in scans]
        if n > 1:
            with Pool(n) as pool:
                sorties_par_moteur[moteur] = pool.map(_tache, taches)
        else:
            sorties_par_moteur[moteur] = [_tache(t) for t in taches]
        journal.info("moteur %s : %d documents", moteur, len(taches))
    resultats: dict[str, Any] = {"n_documents": len(scans), "marge": marge, "moteurs": {}}
    cer_doc: dict[str, list[float]] = {}
    for moteur, sorties in sorties_par_moteur.items():
        cer: list[float] = []
        correct: list[bool] = []
        for s in sorties:
            verite = annotations[s["doc_id"]]["champs"]
            cer.append(float(np.mean([taux_erreur_caracteres(_texte(verite[c]), _texte(s["champs"][c]["valeur"])) for c in CHAMPS])))
            correct.extend(exactitude(s, verite, CHAMPS).values())
        cer_doc[moteur] = cer
        par_page = [s["temps_cpu_s"] / s["nb_pages"] for s in sorties]
        ecoule = [s["temps_ecoule_s"] / s["nb_pages"] for s in sorties]
        resultats["moteurs"][moteur] = {
            "cer_moyen_par_document": resumer(cer).__dict__,
            "exactitude_champs": float(np.mean(correct)),
            "n_champs": len(correct),
            "temps_cpu_s_par_page": resumer(par_page).__dict__,
            "temps_ecoule_s_par_page": resumer(ecoule).__dict__,
        }
        ecrire_json(DOSSIER / f"extraction_moteur_{moteur}.json", {"documents": sorties})
    p = wilcoxon_apparie(cer_doc["easyocr"], cer_doc["tesseract"], alternative="less")
    temps_easy = resultats["moteurs"]["easyocr"]["temps_cpu_s_par_page"]["moyenne"]
    resultats["wilcoxon_easyocr_inferieur"] = p
    resultats["retenu"] = "easyocr" if p < 0.05 and temps_easy < config.section("extraction")["temps_cible_s_par_page"] else "tesseract"
    ecrire_json(DOSSIER / "comparaison_moteurs.json", resultats)


def experience_bout_en_bout(
    config: Configuration, processus: int, predictions_zones: dict[str, list[dict[str, Any]]], nom_detecteur: str
) -> None:
    documents, annotations, plis = memoires_developpement(config)
    validation = [d for d in documents if plis[d["doc_id"]] == 0]
    marge = lire_json(DOSSIER / "marge_recadrage.json")["retenue"]
    moteur = lire_json(DOSSIER / "comparaison_moteurs.json")["retenu"]
    taches = [(d, predictions_zones[d["doc_id"]], moteur, marge) for d in validation]
    with Pool(processus if moteur == "tesseract" else 1) as pool:
        sorties = pool.map(_tache, taches)
    lignes = []
    for s in sorties:
        for champ, ok in exactitude(s, annotations[s["doc_id"]]["champs"], CHAMPS).items():
            lignes.append((s["doc_id"], champ, ok, s["source"]))
    correct = np.array([ok for _, _, ok, _ in lignes], dtype=float)
    par_doc: dict[str, list[bool]] = {}
    for doc_id, _, ok, _ in lignes:
        par_doc.setdefault(doc_id, []).append(ok)
    ids = sorted(par_doc)
    matrice = np.array([par_doc[i] for i in ids], dtype=float)
    ic = bootstrap_ic(lambda idx: float(matrice[idx].mean()), len(ids), graine=config.section("projet")["graine_globale"])
    par_page = [s["temps_cpu_s"] / s["nb_pages"] for s in sorties]
    resultats = {
        "detecteur": nom_detecteur,
        "moteur": moteur,
        "marge": marge,
        "n_documents": len(ids),
        "n_champs": int(correct.size),
        "exactitude_globale": float(correct.mean()),
        "ic95_bootstrap_documents": ic,
        "exactitude_par_champ": {c: float(np.mean([ok for _, ch, ok, _ in lignes if ch == c])) for c in CHAMPS},
        "exactitude_par_source": {
            src: float(np.mean([ok for _, _, ok, s in lignes if s == src])) for src in sorted({s for *_, s in lignes})
        },
        "temps_cpu_s_par_page": resumer(par_page).__dict__,
        "temps_cpu_s_par_page_max": float(np.max(par_page)),
    }
    ecrire_json(DOSSIER / "bout_en_bout_validation.json", resultats)
    ecrire_json(DOSSIER / "extraction_validation.json", {"documents": sorties})


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("etapes", nargs="+", choices=["marge", "moteurs", "bout_en_bout"])
    analyseur.add_argument("--processus", type=int, default=4)
    analyseur.add_argument("--detecteur", default="heuristique", help="nom du fichier de prédictions de validation (1.3)")
    arguments = analyseur.parse_args()
    config = charger_configuration()
    DOSSIER.mkdir(parents=True, exist_ok=True)
    if "marge" in arguments.etapes:
        experience_marge(config, arguments.processus)
    if "moteurs" in arguments.etapes:
        experience_moteurs(config, arguments.processus)
    if "bout_en_bout" in arguments.etapes:
        chemin = RACINE_AXE1 / "resultats" / "1_3_detection" / f"predictions_validation_{arguments.detecteur}.json"
        experience_bout_en_bout(config, arguments.processus, lire_json(chemin), arguments.detecteur)


if __name__ == "__main__":
    main()
