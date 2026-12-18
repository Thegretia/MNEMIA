"""Branche texte GRU : tokenizer, séquences, entraînement, inférence et score_texte par doc_id (tâche J2 de KPOUMIE).

Entraînement sur l'entraînement du développement (plis 1 à 4), inférence sur
la validation (pli 0) : le modèle n'a jamais vu les documents qu'il note. Les
poids et le tokenizer sont écrits hors du dépôt (``<données>/modeles/<version>``,
règle du dépôt : aucun ``.pt`` versionné) ; leurs SHA-256, les scores de
validation et les métriques sont publiés dans ``resultats/1_2_classification``.

Le rechargement des fichiers écrits doit redonner exactement les mêmes scores :
le script le vérifie avant d'écrire le rapport.

Usage : ``python -m sous_axe_1_2_classification.entrainer_gru [--version v0.6.0] [--graine 11]``
"""

from __future__ import annotations

import argparse
import time
from typing import Any

import numpy as np
import torch
from sklearn.metrics import average_precision_score, roc_auc_score

from commun.config import charger_configuration
from commun.fichiers_json import ecrire_json
from commun.metriques import metriques_binaires
from sous_axe_1_2_classification.donnees import charger_jeu
from sous_axe_1_2_classification.experiences import DOSSIER
from sous_axe_1_2_classification.modeles import JETON_INCONNU, JETON_VIDE, ModeleGRU, normaliser_texte
from sous_axe_1_2_classification.persistance import charger, sauvegarder


def statistiques_sequences(modele: ModeleGRU, textes: list[str], longueur: int) -> dict[str, float]:
    """Part des jetons inconnus, part des séquences tronquées et longueur utile moyenne."""
    jetons = modele.tokeniseur.encoder(textes, longueur)
    utiles = jetons != JETON_VIDE
    longueurs_brutes = np.array([len(normaliser_texte(t).split()) for t in textes])
    return {
        "vocabulaire": len(modele.tokeniseur.index) + 2,
        "longueur_sequence": longueur,
        "longueur_utile_moyenne": float(utiles.sum(axis=1).mean()),
        "part_sequences_tronquees": float((longueurs_brutes > longueur).mean()),
        "part_jetons_inconnus": float((jetons == JETON_INCONNU).sum() / max(1, utiles.sum())),
        "textes_vides": int((utiles.sum(axis=1) == 0).sum()),
    }


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--version", default="v0.6.0")
    analyseur.add_argument("--graine", type=int, default=None)
    arguments = analyseur.parse_args()
    torch.set_num_threads(max(1, min(4, torch.get_num_threads())))
    config = charger_configuration()
    parametres = config.section("classification")
    graine = arguments.graine if arguments.graine is not None else parametres["graines"][0]
    jeu = charger_jeu(config)
    entr, val = np.flatnonzero(jeu.plis != 0), np.flatnonzero(jeu.plis == 0)
    textes_entr, textes_val = [jeu.textes[i] for i in entr], [jeu.textes[i] for i in val]

    modele = ModeleGRU(parametres, graine)
    debut = time.perf_counter()
    modele.entrainer(jeu.images[entr], textes_entr, jeu.y[entr])
    duree_entrainement = time.perf_counter() - debut
    debut = time.perf_counter()
    scores = modele.predire(jeu.images[val], textes_val)
    duree_inference = time.perf_counter() - debut

    dossier = config.chemin("modeles") / arguments.version / "classification" / "gru"
    empreintes = sauvegarder(modele, dossier)
    recharge = charger("gru", parametres, dossier, empreintes)
    if not np.array_equal(recharge.predire(jeu.images[val], textes_val), scores):
        raise RuntimeError("les poids rechargés ne redonnent pas les mêmes scores")

    y_val = jeu.y[val]
    ids_val = [jeu.doc_ids[i] for i in val]
    rapport: dict[str, Any] = {
        "version": arguments.version,
        "graine": graine,
        "entrainement": {"documents": len(entr), "memoires": int(jeu.y[entr].sum()), "duree_s": round(duree_entrainement, 2)},
        "validation": {
            "documents": len(val),
            "memoires": int(y_val.sum()),
            "auc": float(roc_auc_score(y_val, scores)),
            "precision_moyenne": float(average_precision_score(y_val, scores)),
            "au_seuil_0_5": metriques_binaires(y_val.tolist(), (scores >= 0.5).astype(int).tolist()).__dict__,
            "inference_ms_par_document": round(1000 * duree_inference / len(val), 3),
        },
        "sequences_entrainement": statistiques_sequences(modele, textes_entr, parametres["longueur_sequence"]),
        "sequences_validation": statistiques_sequences(modele, textes_val, parametres["longueur_sequence"]),
        "hyperparametres": {
            k: parametres[k]
            for k in (
                "taille_vocabulaire",
                "dimension_plongement",
                "dimension_cachee",
                "longueur_sequence",
                "epoques_gru",
                "lot",
                "taux_apprentissage_gru",
            )
        },
        "fichiers_hors_depot": {"dossier": f"<données>/modeles/{arguments.version}/classification/gru", "sha256": empreintes},
        "rechargement_identique": True,
    }
    ecrire_json(DOSSIER / f"gru_{arguments.version}.json", rapport)
    ecrire_json(
        DOSSIER / f"score_texte_validation_{arguments.version}.json", {d: round(float(s), 4) for d, s in zip(ids_val, scores, strict=True)}
    )
    print(
        f"GRU {arguments.version} : AUC validation {rapport['validation']['auc']:.4f}, au seuil 0,5 {rapport['validation']['au_seuil_0_5']}"
    )


if __name__ == "__main__":
    main()
