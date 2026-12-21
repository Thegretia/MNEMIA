"""MobileNetV3 en transfert ImageNet : application des règles 4 et 5 sur les mêmes plis et graines.

Entrées :

* les scores hors pli de MobileNetV3 préentraîné sur ImageNet, produits par
  ``branche_image_mobilenetv3.py cv`` (5 plis de ``decoupage.json`` x graines 11, 22, 33,
  21 époques fixées d'avance, aucun choix sur le pli évalué) ;
* les scores hors pli des autres modèles (``probabilites_hors_pli.json``) et les AUC
  par pli de ``executions.csv``, produits par ``experiences.py`` sur les mêmes plis et graines.

Sorties : AUC moyenne et intervalle (15 mesures), test t corrigé de Nadeau et Bengio
contre la régression logistique sur pixels (règle 4.2) et contre la variante
retenue le 18 décembre, puis fusion calibrée avec le GRU (paire du plan, règle 5).
Le script applique les règles ; il ne modifie ni la configuration ni la version figée.

Usage : ``python -m sous_axe_1_2_classification.comparer_transfert --hors-pli <dossier cv>/hors_pli.json``.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np

from commun.config import charger_configuration
from commun.contrats import cible_label
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from commun.statistiques import resumer
from sous_axe_1_2_classification.analyse import auc_par_pli, comparer, lire_executions, valeurs
from sous_axe_1_2_classification.experiences import DOSSIER, FICHIER_HORS_PLI
from sous_axe_1_2_classification.fusion import construire

NOM_TRANSFERT = "mobilenetv3_imagenet"
ALPHA = 0.05
journal = configurer_journal("comparer_transfert")


def auc_15_mesures(hors_pli: dict[str, dict[str, float]], y: dict[str, int], plis: dict[str, int]) -> dict[tuple[str, str], float]:
    """AUC par (graine, pli) à partir des scores hors pli de chaque graine."""
    resultat: dict[tuple[str, str], float] = {}
    for graine, scores in hors_pli.items():
        resultat |= auc_par_pli(scores, y, plis, graine)
    return resultat


def appliquer_regle_image(test: dict[str, float]) -> bool:
    """Règle 4.2 : le modèle complexe n'est retenu que s'il dépasse significativement la référence."""
    return bool(test["difference_moyenne"] > 0 and test["p"] < ALPHA)


def comparer_transfert(
    hors_pli_transfert: dict[str, dict[str, float]],
    hors_pli_autres: dict[str, Any],
    executions: list[dict[str, Any]],
    y: dict[str, int],
    plis: dict[str, int],
    rappel_cible: float,
) -> dict[str, Any]:
    if set(hors_pli_transfert) != set(hors_pli_autres["pixels_lr"]):
        raise ValueError("graines différentes entre le transfert et les modèles de référence")
    manquants = set(y) - set(next(iter(hors_pli_transfert.values())))
    if manquants:
        raise ValueError(f"{len(manquants)} documents du développement sans score de transfert")
    auc_transfert = auc_15_mesures(hors_pli_transfert, y, plis)
    references = {m: valeurs(executions, "cv", m, "auc") for m in ("pixels_lr", "mobilenetv3_std_aug", "mobilenetv3")}
    comparaisons = {f"{NOM_TRANSFERT}_contre_{m}": comparer(auc_transfert, a) for m, a in references.items() if a}
    ids = sorted(y)
    tableau_y = np.array([y[d] for d in ids])
    tableau_plis = np.array([plis[d] for d in ids])
    image = np.array([np.mean([hors_pli_transfert[g][d] for g in hors_pli_transfert]) for d in ids])
    texte = np.array([np.mean([hors_pli_autres["gru"][g][d] for g in hors_pli_autres["gru"]]) for d in ids])
    fusion = construire(image, texte, tableau_y, tableau_plis, rappel_cible)
    retenu = appliquer_regle_image(comparaisons[f"{NOM_TRANSFERT}_contre_pixels_lr"])
    return {
        "modele": NOM_TRANSFERT,
        "documents": len(ids),
        "memoires": int(tableau_y.sum()),
        "auc_cv": resumer(list(auc_transfert.values())).__dict__,
        "auc_par_graine_et_pli": {f"{g}|{p}": v for (g, p), v in sorted(auc_transfert.items())},
        "references_auc_cv": {m: resumer(list(a.values())).__dict__ for m, a in references.items() if a},
        "comparaisons": comparaisons,
        "regle_4_2": {
            "enonce": "MobileNetV3 retenu seulement s'il dépasse significativement pixels + RL (t corrigé, alpha 0,05)",
            "retenu_par_defaut": retenu,
        },
        "fusion_plan_gru": fusion,
        "test_scelle_utilise": False,
    }


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--hors-pli", type=Path, required=True, help="hors_pli.json écrit par branche_image_mobilenetv3.py cv")
    analyseur.add_argument("--metriques", type=Path, default=None, help="metriques.json du même dossier (paramètres du run)")
    analyseur.add_argument("--sortie", type=Path, default=DOSSIER / "transfert_imagenet.json")
    arguments = analyseur.parse_args()
    config = charger_configuration()
    decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")
    documents = {d["doc_id"]: d for d in lire_json(config.chemin("manifeste"))["documents"]}
    plis = {d: int(p) for d, p in decoupage["plis"].items()}
    y = {d: cible_label(documents[d]["label"]) for d in plis}
    brut = lire_json(arguments.hors_pli)
    hors_pli_transfert = next(iter(brut.values())) if len(brut) == 1 else brut[NOM_TRANSFERT]
    resultat = comparer_transfert(
        hors_pli_transfert,
        lire_json(FICHIER_HORS_PLI),
        lire_executions(),
        y,
        plis,
        config.section("classification")["rappel_cible_reglage"],
    )
    if arguments.metriques:
        run = lire_json(arguments.metriques)
        cles = ("img_size", "unfreeze_last", "lr", "epochs", "augmentation", "init_weights", "secondes", "torch")
        resultat["parametres_run"] = {k: run[k] for k in cles if k in run}
    ecrire_json(arguments.sortie, resultat)
    c = resultat["comparaisons"][f"{NOM_TRANSFERT}_contre_pixels_lr"]
    journal.info(
        "AUC %.3f (écart-type %.3f, n = %d) ; contre pixels : différence %.3f, p = %.4f ; poids image de la fusion %.2f",
        resultat["auc_cv"]["moyenne"],
        resultat["auc_cv"]["ecart_type"],
        resultat["auc_cv"]["n"],
        c["difference_moyenne"],
        c["p"],
        resultat["fusion_plan_gru"]["poids_image"],
    )


if __name__ == "__main__":
    main()
