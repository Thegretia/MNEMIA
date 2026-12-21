"""Analyse des expériences de classification : classement, tests appariés, fusion et seuil.

Applique les règles 4 et 5 de docs/regles_decision.md aux fichiers produits
par experiences.py et écrit la synthèse ``analyse_classification.json``.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from commun.config import charger_configuration
from commun.contrats import cible_label
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from commun.metriques import choisir_seuil, metriques_binaires
from commun.statistiques import resumer, t_corrige_nadeau_bengio
from sous_axe_1_2_classification.experiences import DOSSIER, FICHIER_EXECUTIONS, FICHIER_HORS_PLI

GRILLE_POIDS = [round(0.1 * k, 1) for k in range(11)]
RAPPORT_TEST_ENTRAINEMENT = 1 / 4
journal = configurer_journal("analyse_classification")


def lire_executions() -> list[dict[str, Any]]:
    with FICHIER_EXECUTIONS.open(encoding="utf-8") as flux:
        return list(csv.DictReader(flux))


def valeurs(
    executions: list[dict[str, Any]], protocole: str, modele: str, metrique: str, fraction: str = "1.0"
) -> dict[tuple[str, str], float]:
    return {
        (e["graine"], e["pli"]): float(e[metrique])
        for e in executions
        if e["protocole"] == protocole and e["modele"] == modele and e["fraction"] == fraction
    }


def comparer(a: dict[tuple[str, str], float], b: dict[tuple[str, str], float]) -> dict[str, float]:
    """Test t corrigé de Nadeau et Bengio sur les différences appariées a - b."""
    cles = sorted(set(a) & set(b))
    differences = [a[k] - b[k] for k in cles]
    t, p = t_corrige_nadeau_bengio(differences, n_entrainement=4, n_test=1)
    return {"n": len(cles), "difference_moyenne": float(np.mean(differences)), "t": t, "p": p}


def fusion_imbriquee(
    scores_image: dict[str, float], scores_texte: dict[str, float], y: dict[str, int], plis: dict[str, int], methode: str
) -> dict[str, float]:
    """Scores fusionnés hors pli : poids ou empilement appris sur les quatre autres plis."""
    fusion: dict[str, float] = {}
    for pli in sorted(set(plis.values())):
        apprentissage = [d for d in y if plis[d] != pli]
        cible = [d for d in y if plis[d] == pli]
        if methode == "moyenne_ponderee":
            meilleur = max(
                GRILLE_POIDS,
                key=lambda w: roc_auc_score(
                    [y[d] for d in apprentissage], [w * scores_image[d] + (1 - w) * scores_texte[d] for d in apprentissage]
                ),
            )
            fusion.update({d: meilleur * scores_image[d] + (1 - meilleur) * scores_texte[d] for d in cible})
        else:
            x = np.array([[scores_image[d], scores_texte[d]] for d in apprentissage])
            empilement = LogisticRegression().fit(x, [y[d] for d in apprentissage])
            x_cible = np.array([[scores_image[d], scores_texte[d]] for d in cible])
            fusion.update(dict(zip(cible, empilement.predict_proba(x_cible)[:, 1], strict=True)))
    return fusion


def auc_par_pli(scores: dict[str, float], y: dict[str, int], plis: dict[str, int], graine: str) -> dict[tuple[str, str], float]:
    return {
        (graine, str(pli)): float(roc_auc_score([y[d] for d in y if plis[d] == pli], [scores[d] for d in y if plis[d] == pli]))
        for pli in sorted(set(plis.values()))
    }


def seuil_imbrique(scores: dict[str, float], y: dict[str, int], plis: dict[str, int], rappel_cible: float) -> dict[str, Any]:
    """Seuil choisi sur quatre plis, appliqué au cinquième : estimation honnête du rappel obtenu."""
    predits: dict[str, int] = {}
    for pli in sorted(set(plis.values())):
        apprentissage = [d for d in y if plis[d] != pli]
        seuil = choisir_seuil([scores[d] for d in apprentissage], [y[d] for d in apprentissage], rappel_cible)
        predits.update({d: int(scores[d] >= seuil) for d in y if plis[d] == pli})
    ids = sorted(y)
    m = metriques_binaires([y[d] for d in ids], [predits[d] for d in ids])
    return m.__dict__


def main() -> None:
    config = charger_configuration()
    parametres = config.section("classification")
    executions = lire_executions()
    hors_pli = lire_json(FICHIER_HORS_PLI)
    decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")
    documents = {d["doc_id"]: d for d in lire_json(config.chemin("manifeste"))["documents"]}
    plis = {d: int(p) for d, p in decoupage["plis"].items()}
    y = {d: cible_label(documents[d]["label"]) for d in plis}
    modeles = sorted({e["modele"] for e in executions})
    synthese: dict[str, Any] = {"n_documents": len(y), "n_memoires": int(sum(y.values())), "modeles": {}, "comparaisons": {}}

    auc = {m: valeurs(executions, "cv", m, "auc") for m in modeles}
    for m in modeles:
        synthese["modeles"][m] = {
            "auc_cv": resumer(list(auc[m].values())).__dict__,
            "precision_moyenne_cv": resumer(list(valeurs(executions, "cv", m, "precision_moyenne").values())).__dict__,
            "auc_temporel": resumer(list(valeurs(executions, "temporel", m, "auc").values())).__dict__,
            "courbe_apprentissage": {
                f: resumer(list(valeurs(executions, "cv" if f == "1.0" else "courbe", m, "auc", f).values())).__dict__
                for f in ("0.25", "0.5", "1.0")
                if valeurs(executions, "cv" if f == "1.0" else "courbe", m, "auc", f)
            },
            "temps_entrainement_s": resumer(list(valeurs(executions, "cv", m, "temps_entrainement_s").values())).__dict__,
            "temps_inference_ms_par_doc": resumer(list(valeurs(executions, "cv", m, "temps_inference_ms_par_doc").values())).__dict__,
        }
    synthese["comparaisons"]["gru_contre_tfidf_lr"] = comparer(auc["gru"], auc["tfidf_lr"])
    image_plan = parametres.get("branche_image", "mobilenetv3") if parametres.get("branche_image") in auc else "mobilenetv3"
    for modele_image in sorted(m for m in auc if m.startswith("mobilenetv3")):
        synthese["comparaisons"][f"{modele_image}_contre_pixels_lr"] = comparer(auc[modele_image], auc["pixels_lr"])
    branche_texte = (
        "gru"
        if synthese["comparaisons"]["gru_contre_tfidf_lr"]["p"] < 0.05
        and synthese["comparaisons"]["gru_contre_tfidf_lr"]["difference_moyenne"] > 0
        else "tfidf_lr"
    )
    branche_image = (
        image_plan
        if synthese["comparaisons"][f"{image_plan}_contre_pixels_lr"]["p"] < 0.05
        and synthese["comparaisons"][f"{image_plan}_contre_pixels_lr"]["difference_moyenne"] > 0
        else "pixels_lr"
    )
    synthese["branches_retenues"] = {"texte": branche_texte, "image": branche_image}

    # Fusion : évaluée pour la paire imposée par le plan et pour la paire retenue par la règle.
    paires = {"plan": (image_plan, "gru"), "regle": (branche_image, branche_texte)}
    synthese["fusion"] = {}
    for nom_paire, (image, texte) in paires.items():
        auc_fusion: dict[str, dict[tuple[str, str], float]] = defaultdict(dict)
        for graine in map(str, parametres["graines"]):
            for methode in ("moyenne_ponderee", "empilement"):
                scores = fusion_imbriquee(hors_pli[image][graine], hors_pli[texte][graine], y, plis, methode)
                auc_fusion[methode].update(auc_par_pli(scores, y, plis, graine))
        meilleure_branche = max((image, texte), key=lambda m: float(np.mean(list(auc[m].values()))))
        bloc: dict[str, Any] = {"image": image, "texte": texte, "meilleure_branche": meilleure_branche}
        for methode, valeurs_auc in auc_fusion.items():
            bloc[methode] = {
                "auc_cv": resumer(list(valeurs_auc.values())).__dict__,
                "contre_meilleure_branche": comparer(valeurs_auc, auc[meilleure_branche]),
            }
        ponderee = bloc["moyenne_ponderee"]["contre_meilleure_branche"]
        if ponderee["p"] < 0.05 and ponderee["difference_moyenne"] > 0:
            empilement = comparer(auc_fusion["empilement"], auc_fusion["moyenne_ponderee"])
            bloc["empilement_contre_ponderee"] = empilement
            bloc["retenue"] = "empilement" if empilement["p"] < 0.05 and empilement["difference_moyenne"] > 0 else "moyenne_ponderee"
        else:
            bloc["retenue"] = "branche_seule:" + meilleure_branche

        # Poids final et seuil : prédictions hors pli moyennées sur les graines.
        moyenne_image = {d: float(np.mean([hors_pli[image][g][d] for g in map(str, parametres["graines"])])) for d in y}
        moyenne_texte = {d: float(np.mean([hors_pli[texte][g][d] for g in map(str, parametres["graines"])])) for d in y}
        ids = sorted(y)
        poids = max(
            GRILLE_POIDS, key=lambda w: roc_auc_score([y[d] for d in ids], [w * moyenne_image[d] + (1 - w) * moyenne_texte[d] for d in ids])
        )
        fusion = {d: poids * moyenne_image[d] + (1 - poids) * moyenne_texte[d] for d in ids}
        seuil = choisir_seuil([fusion[d] for d in ids], [y[d] for d in ids], parametres["rappel_cible_reglage"])
        bloc["poids_image"] = poids
        bloc["seuil"] = seuil
        # Repli quand le texte est illisible : seuil propre à la branche image seule.
        seuil_image = choisir_seuil([moyenne_image[d] for d in ids], [y[d] for d in ids], parametres["rappel_cible_reglage"])
        bloc["seuil_image_seule"] = seuil_image
        bloc["image_seule_hors_pli"] = metriques_binaires([y[d] for d in ids], [int(moyenne_image[d] >= seuil_image) for d in ids]).__dict__
        bloc["hors_pli_au_seuil"] = metriques_binaires([y[d] for d in ids], [int(fusion[d] >= seuil) for d in ids]).__dict__
        bloc["seuil_imbrique"] = seuil_imbrique(fusion, y, plis, parametres["rappel_cible_reglage"])
        par_type = {}
        for type_pdf in ("numerique", "scan"):
            sous = [d for d in ids if documents[d]["type_pdf"] == type_pdf]
            par_type[type_pdf] = metriques_binaires([y[d] for d in sous], [int(fusion[d] >= seuil) for d in sous]).__dict__
        bloc["hors_pli_par_type"] = par_type
        synthese["fusion"][nom_paire] = bloc
    ecrire_json(DOSSIER / "analyse_classification.json", synthese)
    journal.info("branches retenues : %s", synthese["branches_retenues"])


if __name__ == "__main__":
    main()
