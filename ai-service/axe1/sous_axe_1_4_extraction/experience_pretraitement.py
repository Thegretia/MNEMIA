"""Comparaison des prétraitements de scans pour Tesseract (règle 3 des règles de décision).

Échantillon : couverture et page de résumé des documents scannés du
développement. Chaque page est rendue à la résolution native du scan, passée
par chaque variante puis reconnue par Tesseract ; le CER est calculé contre la
transcription de vérité. Sortie : un CSV par page et variante, et la décision.
"""

from __future__ import annotations

import argparse
import csv
import random
import time
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from commun.metriques import taux_erreur_caracteres
from commun.pretraitement_image import VARIANTES, estimer_inclinaison, nettete_laplacien
from commun.statistiques import permutation_signes, resumer, wilcoxon_apparie
from sous_axe_1_1_corpus.scan import rendre_pages
from sous_axe_1_4_extraction.ocr import MoteurTesseract

DOSSIER_RESULTATS = RACINE_AXE1 / "resultats" / "1_4_extraction"
journal = configurer_journal("pretraitement")


def holm(p_valeurs: dict[str, float]) -> dict[str, float]:
    """P-valeurs ajustées par la méthode de Holm."""
    ordre = sorted(p_valeurs, key=p_valeurs.__getitem__)
    m = len(ordre)
    ajustees: dict[str, float] = {}
    courant = 0.0
    for rang, cle in enumerate(ordre):
        courant = max(courant, min(1.0, (m - rang) * p_valeurs[cle]))
        ajustees[cle] = courant
    return ajustees


def _traiter_page(arguments: tuple[str, int, str, str, int, int]) -> list[dict[str, Any]]:
    doc_id, page, chemin_pdf, verite, dpi, psm = arguments
    image = np.asarray(rendre_pages(Path(chemin_pdf), dpi)[page - 1])
    moteur = MoteurTesseract("fra", psm)
    lignes = []
    for nom, fonction in VARIANTES.items():
        debut = time.process_time()
        pretraitee = fonction(image)
        resultat = moteur.reconnaitre(pretraitee)
        duree = time.process_time() - debut
        lignes.append(
            {
                "doc_id": doc_id,
                "page": page,
                "variante": nom,
                "cer": round(taux_erreur_caracteres(verite, resultat.texte), 5),
                "confiance": round(resultat.confiance_moyenne, 4),
                "temps_cpu_s": round(duree, 3),
                "nettete": round(nettete_laplacien(image), 2),
                "contraste": round(float(image.std()), 2),
                "inclinaison_estimee": estimer_inclinaison(image),
            }
        )
    return lignes


def lire_csv(chemin: Path) -> list[dict[str, Any]]:
    with chemin.open(encoding="utf-8") as flux:
        return [{**r, "cer": float(r["cer"]), "temps_cpu_s": float(r["temps_cpu_s"])} for r in csv.DictReader(flux)]


def decider(lignes: list[dict[str, Any]], test: str, candidates: list[str] | None = None) -> dict[str, Any]:
    """Applique la règle : plus bas CER moyen parmi les variantes significativement meilleures que « aucun »."""
    cles = sorted({(ligne["doc_id"], int(ligne["page"])) for ligne in lignes})
    index = {(ligne["doc_id"], int(ligne["page"]), ligne["variante"]): ligne for ligne in lignes}
    cer = {v: [index[(d, p, v)]["cer"] for d, p in cles] for v in VARIANTES}
    temps = {v: [index[(d, p, v)]["temps_cpu_s"] for d, p in cles] for v in VARIANTES}
    comparees = candidates or [v for v in VARIANTES if v != "aucun"]
    if test == "wilcoxon":
        p_bruts = {v: wilcoxon_apparie(cer[v], cer["aucun"], alternative="less") for v in comparees}
    else:
        p_bruts = {v: permutation_signes(cer[v], cer["aucun"]) for v in comparees}
    p_holm = holm(p_bruts)
    significatives = [v for v in p_holm if p_holm[v] < 0.05]
    retenue = min(significatives, key=lambda v: float(np.mean(cer[v]))) if significatives else "aucun"
    return {
        "pages": len(cles),
        "documents": len({d for d, _ in cles}),
        "test": test,
        "candidates": comparees,
        "variantes": {
            v: {
                "cer": resumer(cer[v]).__dict__,
                "cer_mediane": float(np.median(cer[v])),
                "part_pages_cer_sup_0_5": float(np.mean(np.array(cer[v]) > 0.5)),
                "temps_cpu_s": resumer(temps[v]).__dict__,
                "p_unilaterale": p_bruts.get(v),
                "p_holm": p_holm.get(v),
            }
            for v in VARIANTES
        },
        "retenue": retenue,
    }


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--documents", type=int, default=50, help="nombre de documents scannés tirés")
    analyseur.add_argument("--processus", type=int, default=4)
    analyseur.add_argument("--echantillon", choices=["exploration", "confirmation"], default="exploration")
    analyseur.add_argument("--test", choices=["wilcoxon", "permutation"], default="wilcoxon")
    analyseur.add_argument("--candidates", nargs="+", default=None, help="variantes comparées à « aucun »")
    analyseur.add_argument("--analyse-seule", action="store_true", help="recalcule la décision depuis le CSV existant")
    arguments = analyseur.parse_args()
    DOSSIER_RESULTATS.mkdir(parents=True, exist_ok=True)
    fichier_csv = DOSSIER_RESULTATS / f"pretraitement_{arguments.echantillon}_par_page.csv"
    if not arguments.analyse_seule:
        mesurer(arguments.documents, arguments.processus, arguments.echantillon, fichier_csv)
    synthese = decider(lire_csv(fichier_csv), arguments.test, arguments.candidates)
    synthese["echantillon"] = arguments.echantillon
    ecrire_json(DOSSIER_RESULTATS / f"pretraitement_{arguments.echantillon}_{arguments.test}.json", synthese)
    journal.info("échantillon %s, test %s : variante retenue %s", arguments.echantillon, arguments.test, synthese["retenue"])


def mesurer(nb_documents: int, processus: int, echantillon: str, fichier_csv: Path) -> None:
    """Tire les documents (l'échantillon de confirmation exclut ceux de l'exploration) et mesure toutes les variantes."""
    config = charger_configuration()
    extraction = config.section("extraction")
    documents = lire_json(config.chemin("manifeste"), schema="documents")["documents"]
    annotations = {a["doc_id"]: a for a in lire_json(config.chemin("annotations"))["annotations"]}
    developpement = set(lire_json(config.chemin("decoupages") / "decoupage.json")["developpement"])
    scans = [d for d in documents if d["type_pdf"] == "scan" and d["doc_id"] in developpement]
    tirage = random.Random(config.section("projet")["graine_globale"])
    exploration = tirage.sample(scans, min(nb_documents, len(scans)))
    if echantillon == "exploration":
        retenus = exploration
    else:
        deja = {d["doc_id"] for d in exploration}
        restants = [d for d in scans if d["doc_id"] not in deja]
        retenus = random.Random(config.section("projet")["graine_globale"] + 1).sample(restants, min(nb_documents, len(restants)))
    taches = []
    for d in sorted(retenus, key=lambda d: d["doc_id"]):
        transcription = lire_json(config.chemin("transcriptions") / f"{d['doc_id']}.json")
        pages = {1}
        page_resume = annotations[d["doc_id"]].get("page_resume")
        if page_resume:
            pages.add(page_resume)
        for p in sorted(pages):
            verite = transcription["pages"][p - 1]["texte"]
            taches.append(
                (d["doc_id"], p, str(config.racine_donnees / d["fichier"]), verite, extraction["dpi_ocr"], extraction["psm_tesseract"])
            )
    journal.info("%d pages, %d variantes", len(taches), len(VARIANTES))
    with Pool(processus) as pool:
        lignes = [ligne for lot in pool.map(_traiter_page, taches) for ligne in lot]
    with fichier_csv.open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=list(lignes[0]))
        ecrivain.writeheader()
        ecrivain.writerows(lignes)


if __name__ == "__main__":
    main()
