"""Contrôle de lisibilité des scans synthétiques du développement.

Pour chaque page scannée : netteté (variance du laplacien), contraste
(écart-type des niveaux de gris) et inclinaison estimée. Ces indicateurs sont
rapprochés du CER Tesseract mesuré par l'expérience de prétraitement (1.4)
sur les échantillons d'exploration et de confirmation ; la corrélation de Spearman indique lesquels
prédisent une page difficile. Une page est dite exploitable pour l'OCR si son
CER, avec le prétraitement retenu, est au plus de 0,10.
"""

from __future__ import annotations

import csv
from multiprocessing import Pool
from typing import Any

import numpy as np
from PIL import Image
from scipy import stats

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from commun.pretraitement_image import estimer_inclinaison, nettete_laplacien

SEUIL_CER_EXPLOITABLE = 0.10
DOSSIER = RACINE_AXE1 / "resultats" / "1_1_corpus"
journal = configurer_journal("lisibilite")


def _indicateurs(arguments: tuple[str, int, str]) -> dict[str, Any]:
    doc_id, page, chemin = arguments
    gris = np.asarray(Image.open(chemin).convert("L"))
    return {
        "doc_id": doc_id,
        "page": page,
        "nettete": round(nettete_laplacien(gris), 2),
        "contraste": round(float(gris.std()), 2),
        "inclinaison_estimee": estimer_inclinaison(gris),
    }


def main() -> None:
    config = charger_configuration()
    documents = lire_json(config.chemin("manifeste"), schema="documents")["documents"]
    complements = lire_json(config.chemin("caches") / "complements_generation.json")
    taches = [
        (d["doc_id"], p["page"], str(config.racine_donnees / p["image"])) for d in documents if d["type_pdf"] == "scan" for p in d["pages"]
    ]
    with Pool(4) as pool:
        lignes = pool.map(_indicateurs, taches)
    for ligne in lignes:
        ligne["angle_applique"] = round(complements[ligne["doc_id"]]["degradation"]["angle_deg"], 3)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    with (DOSSIER / "lisibilite_scans.csv").open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=list(lignes[0]))
        ecrivain.writeheader()
        ecrivain.writerows(lignes)

    dossier_14 = RACINE_AXE1 / "resultats" / "1_4_extraction"
    retenue = lire_json(dossier_14 / "pretraitement_decision.json")["retenue"]
    cer_par_page: dict[tuple[str, int], float] = {}
    cer_sans: dict[tuple[str, int], float] = {}
    for echantillon in ("exploration", "confirmation"):
        with (dossier_14 / f"pretraitement_{echantillon}_par_page.csv").open(encoding="utf-8") as flux:
            for ligne in csv.DictReader(flux):
                cle = (ligne["doc_id"], int(ligne["page"]))
                if ligne["variante"] == retenue:
                    cer_par_page[cle] = float(ligne["cer"])
                elif ligne["variante"] == "aucun":
                    cer_sans[cle] = float(ligne["cer"])
    communes = [ligne for ligne in lignes if (ligne["doc_id"], ligne["page"]) in cer_par_page]
    cer = np.array([cer_par_page[(ligne["doc_id"], ligne["page"])] for ligne in communes])
    cer_brut = np.array([cer_sans[(ligne["doc_id"], ligne["page"])] for ligne in communes])
    correlations = {}
    for indicateur in ("nettete", "contraste"):
        valeurs = [ligne[indicateur] for ligne in communes]
        rho, p = stats.spearmanr(valeurs, cer_brut)
        rho_r, p_r = stats.spearmanr(valeurs, cer)
        correlations[indicateur] = {
            "sans_pretraitement": {"rho_spearman": float(rho), "p": float(p)},
            "avec_pretraitement_retenu": {"rho_spearman": float(rho_r), "p": float(p_r)},
        }
    erreur_angle = np.abs(
        np.array([ligne["inclinaison_estimee"] for ligne in lignes]) + np.array([ligne["angle_applique"] for ligne in lignes])
    )
    synthese = {
        "pages_scannees_developpement": len(lignes),
        "pages_avec_cer": len(communes),
        "pretraitement_retenu": retenue,
        "seuil_cer_exploitable": SEUIL_CER_EXPLOITABLE,
        "part_exploitable": float(np.mean(cer <= SEUIL_CER_EXPLOITABLE)),
        "part_exploitable_sans_pretraitement": float(np.mean(cer_brut <= SEUIL_CER_EXPLOITABLE)),
        "cer_quantiles": {q: float(np.quantile(cer, q)) for q in (0.1, 0.5, 0.9)},
        "correlations_avec_cer": correlations,
        "redressement_erreur_absolue_deg": {
            "mediane": float(np.median(erreur_angle)),
            "q90": float(np.quantile(erreur_angle, 0.9)),
        },
        "indicateurs_quantiles": {
            k: {q: float(np.quantile([ligne[k] for ligne in lignes], q)) for q in (0.1, 0.5, 0.9)} for k in ("nettete", "contraste")
        },
    }
    ecrire_json(DOSSIER / "lisibilite_synthese.json", synthese)
    journal.info("part des pages exploitables : %.3f sur %d", synthese["part_exploitable"], len(communes))


if __name__ == "__main__":
    main()
