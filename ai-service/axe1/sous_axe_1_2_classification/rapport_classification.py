"""Rapport de classification hors pli : rappel, précision, matrices de confusion, erreurs (tâche J2 de DILANGUE).

Trois configurations, toutes mesurées hors pli avec un seuil appris sur les
quatre autres plis (aucune décision n'a vu le document qu'elle classe) :

- ``fusion`` : MobileNetV3 + GRU calibrés, poids choisi hors pli (``fusion.py``) ;
- ``texte_seul`` : GRU calibré ;
- ``image_seule`` : MobileNetV3 calibré (repli quand le texte manque).

Pour chacune : matrice de confusion, rappel, précision, F1, exactitude, détail
par type de PDF (numérique, scan) et liste des documents mal classés avec leurs
scores. La dispersion entre graines est donnée par l'AUC de chaque graine.

Usage : ``python -m sous_axe_1_2_classification.rapport_classification`` depuis ``ai-service/axe1``.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import roc_auc_score

from commun.config import charger_configuration
from commun.contrats import cible_label
from commun.fichiers_json import ecrire_json, lire_json
from commun.metriques import metriques_binaires
from sous_axe_1_2_classification.experiences import DOSSIER, FICHIER_HORS_PLI
from sous_axe_1_2_classification.fusion import calibrer_hors_pli, decisions_imbriquees, scores_moyens

FICHIER_RAPPORT = DOSSIER / "rapport_classification.json"


def bloc_metriques(y: np.ndarray, decisions: np.ndarray) -> dict[str, Any]:
    m = metriques_binaires(y.tolist(), decisions.tolist()).__dict__
    m["matrice_confusion"] = {
        "reel_memoire": {"predit_memoire": m["vp"], "predit_autre": m["fn"]},
        "reel_autre": {"predit_memoire": m["fp"], "predit_autre": m["vn"]},
    }
    return m


def evaluer_configuration(
    nom: str,
    scores: np.ndarray,
    decisions: np.ndarray,
    y: np.ndarray,
    ids: list[str],
    types: np.ndarray,
    contexte: dict[str, np.ndarray],
) -> dict[str, Any]:
    resultat: dict[str, Any] = {"global": bloc_metriques(y, decisions), "par_type": {}}
    for type_pdf in sorted(set(types.tolist())):
        masque = types == type_pdf
        resultat["par_type"][type_pdf] = bloc_metriques(y[masque], decisions[masque])
    erreurs = []
    for i in np.flatnonzero(decisions != y):
        ligne = {
            "doc_id": ids[i],
            "label": "memoire" if y[i] else "autre",
            "type_pdf": str(types[i]),
            f"score_{nom}": round(float(scores[i]), 4),
        }
        ligne |= {cle: round(float(valeurs[i]), 4) for cle, valeurs in contexte.items()}
        ligne["erreur"] = "faux négatif" if y[i] else "faux positif"
        erreurs.append(ligne)
    resultat["erreurs"] = erreurs
    return resultat


def construire_rapport(
    hors_pli: dict[str, Any],
    ids: list[str],
    y: np.ndarray,
    plis: np.ndarray,
    types: np.ndarray,
    rappel_cible: float,
    image: str = "mobilenetv3",
) -> dict[str, Any]:
    brut_image, brut_texte = scores_moyens(hors_pli, image, ids), scores_moyens(hors_pli, "gru", ids)
    p_image, p_texte = calibrer_hors_pli(brut_image, y, plis), calibrer_hors_pli(brut_texte, y, plis)
    contexte = {"p_image": p_image, "p_texte": p_texte}
    fusion, d_fusion, poids = decisions_imbriquees(p_image, p_texte, y, plis, rappel_cible)
    _, d_texte, _ = decisions_imbriquees(p_image, p_texte, y, plis, rappel_cible, poids_fixe=0.0)
    _, d_image, _ = decisions_imbriquees(p_image, p_texte, y, plis, rappel_cible, poids_fixe=1.0)
    auc_graines = {
        modele: {g: float(roc_auc_score(y, [hors_pli[modele][g][d] for d in ids])) for g in sorted(hors_pli[modele])}
        for modele in (image, "gru")
    }
    return {
        "documents": len(ids),
        "memoires": int(y.sum()),
        "rappel_reglage": rappel_cible,
        "objectif_O1_rappel": 0.85,
        "poids_image_par_pli": poids,
        "auc_par_graine": auc_graines,
        "configurations": {
            "fusion": evaluer_configuration("fusion", fusion, d_fusion, y, ids, types, contexte),
            "texte_seul": evaluer_configuration("texte", p_texte, d_texte, y, ids, types, contexte),
            "image_seule": evaluer_configuration("image", p_image, d_image, y, ids, types, contexte),
        },
    }


def main() -> None:
    config = charger_configuration()
    decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")
    documents = {d["doc_id"]: d for d in lire_json(config.chemin("manifeste"))["documents"]}
    ids = sorted(decoupage["plis"])
    y = np.array([cible_label(documents[d]["label"]) for d in ids])
    plis = np.array([int(decoupage["plis"][d]) for d in ids])
    types = np.array([documents[d]["type_pdf"] for d in ids])
    parametres = config.section("classification")
    image = parametres.get("branche_image", "mobilenetv3")
    rapport = construire_rapport(lire_json(FICHIER_HORS_PLI), ids, y, plis, types, parametres["rappel_cible_reglage"], image)
    rapport["branche_image"] = image
    ecrire_json(FICHIER_RAPPORT, rapport)
    for nom, bloc in rapport["configurations"].items():
        g = bloc["global"]
        print(f"{nom:12s} rappel {g['rappel']:.3f} précision {g['precision']:.3f} VP {g['vp']} FP {g['fp']} FN {g['fn']} VN {g['vn']}")


if __name__ == "__main__":
    main()
