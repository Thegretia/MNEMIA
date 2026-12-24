"""Candidat de version pour la paire du plan : MobileNetV3 en transfert ImageNet et GRU, fusionnés.

Ce script prépare un candidat ; il ne le promeut pas et ne change pas la version
figée. La promotion et la publication restent une décision nominative du
responsable d'axe (registre de ``boucle_controlee``, puis ``version_publiee``).

Étapes :

1. GRU et MobileNetV3 en transfert entraînés sur tout le développement, graine 11,
   avec les réglages mesurés en validation croisée ;
2. poids de fusion et seuils repris des prédictions hors pli (règle 5) : le poids
   de l'image est celui de ``transfert_imagenet_20261219.json``, les seuils sont
   choisis au rappel de réglage (0,90) sur les scores bruts moyennés sur les graines,
   comme pour la version figée ;
3. inscription du candidat au registre, avec ses empreintes et ses métriques hors pli.

Détection et extraction sont celles de la version figée v0.5.0.

Usage : ``python -m sous_axe_1_2_classification.entrainer_candidat_plan --version v1.0.0-plan --hors-pli-image <hors_pli.json>``.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
import torch

from commun.config import RACINE_AXE1, charger_configuration
from commun.contrats import cible_label
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from commun.metriques import choisir_seuil, metriques_binaires
from integration_recette.boucle_controlee.registre import enregistrer_candidat
from sous_axe_1_2_classification import branche_image_mobilenetv3 as bim
from sous_axe_1_2_classification import transfert_imagenet
from sous_axe_1_2_classification.donnees import charger_jeu
from sous_axe_1_2_classification.experiences import DOSSIER, FICHIER_HORS_PLI
from sous_axe_1_2_classification.modeles import creer_modele
from sous_axe_1_2_classification.persistance import sauvegarder

journal = configurer_journal("entrainer_candidat_plan")


def scores_moyens(hors_pli: dict[str, dict[str, float]], ids: list[str]) -> np.ndarray:
    return np.array([np.mean([hors_pli[g][d] for g in hors_pli]) for d in ids])


def seuils_et_metriques(
    image: np.ndarray, texte: np.ndarray, y: np.ndarray, poids_image: float, rappel_cible: float
) -> tuple[dict[str, float], dict[str, Any]]:
    """Seuils de la fusion, de l'image seule et du texte seul, au rappel de réglage, sur les scores bruts hors pli."""
    fusion = poids_image * image + (1 - poids_image) * texte
    seuils = {
        "seuil": choisir_seuil(fusion, y, rappel_cible),
        "seuil_image_seule": choisir_seuil(image, y, rappel_cible),
        "seuil_texte_seul": choisir_seuil(texte, y, rappel_cible),
    }
    metriques = {
        "fusion_hors_pli": metriques_binaires(y.tolist(), (fusion >= seuils["seuil"]).astype(int).tolist()).__dict__,
        "image_seule_hors_pli": metriques_binaires(y.tolist(), (image >= seuils["seuil_image_seule"]).astype(int).tolist()).__dict__,
        "texte_seul_hors_pli": metriques_binaires(y.tolist(), (texte >= seuils["seuil_texte_seul"]).astype(int).tolist()).__dict__,
    }
    return seuils, metriques


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--version", default="v1.0.0-plan")
    analyseur.add_argument("--hors-pli-image", type=Path, required=True, help="hors_pli.json de branche_image_mobilenetv3.py cv")
    analyseur.add_argument("--comparaison", type=Path, default=DOSSIER / "transfert_imagenet_20261219.json")
    arguments = analyseur.parse_args()
    torch.set_num_threads(4)
    config = charger_configuration()
    parametres = config.section("classification")
    graine = int(parametres["graines"][0])
    racine = config.chemin("modeles") / arguments.version / "classification"

    jeu = charger_jeu(config)
    gru = creer_modele("gru", parametres, graine)
    gru.entrainer(jeu.images, jeu.textes, jeu.y)
    empreintes_gru = sauvegarder(gru, racine / "gru")
    journal.info("GRU entraîné sur %d documents", len(jeu.y))

    entrainement, validation = bim.rows_from_corpus(config)
    lignes = entrainement + validation
    empreintes_image = transfert_imagenet.entrainer(lignes, racine / transfert_imagenet.NOM, graine)
    journal.info("MobileNetV3 en transfert entraîné sur %d documents", len(lignes))

    decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")
    documents = {d["doc_id"]: d for d in lire_json(config.chemin("manifeste"))["documents"]}
    ids = sorted(decoupage["plis"])
    y = np.array([cible_label(documents[d]["label"]) for d in ids])
    brut = lire_json(arguments.hors_pli_image)
    hors_pli_image = next(iter(brut.values()))
    image = scores_moyens(hors_pli_image, ids)
    texte = scores_moyens(lire_json(FICHIER_HORS_PLI)["gru"], ids)
    poids_image = float(lire_json(arguments.comparaison)["fusion_plan_gru"]["poids_image"])
    seuils, metriques = seuils_et_metriques(image, texte, y, poids_image, parametres["rappel_cible_reglage"])

    figee = lire_json(RACINE_AXE1 / "resultats" / "version_v0.5.0.json")
    composants = {
        "classification": {
            "image": {
                "nom": transfert_imagenet.NOM,
                "dossier": f"{arguments.version}/classification/{transfert_imagenet.NOM}",
                "empreintes": empreintes_image,
            },
            "texte": {"nom": "gru", "dossier": f"{arguments.version}/classification/gru", "empreintes": empreintes_gru},
            "poids_image": poids_image,
            **seuils,
        },
        "detection": figee["detection"],
        "extraction": figee["extraction"],
    }
    enregistrer_candidat(config.chemin_boucle("registre"), arguments.version, composants, metriques)
    ecrire_json(
        DOSSIER / f"candidat_{arguments.version}.json", {"version": arguments.version, "composants": composants, "metriques": metriques}
    )
    journal.info("candidat %s inscrit au registre ; seuils %s", arguments.version, seuils)


if __name__ == "__main__":
    main()
