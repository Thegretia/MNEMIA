"""Entraînement des modèles figés de la classification et prédictions de validation.

Les quatre modèles sont réentraînés sur tout le développement avec la
première graine. Les prédictions de validation (predictions.json) proviennent
des modèles entraînés sur les plis 1 à 4 de la validation croisée (graine
11, pli 0), donc de modèles qui n'ont pas vu ces documents.
"""

from __future__ import annotations

import argparse
from typing import Any

import torch

from commun.config import charger_configuration
from commun.contrats import VERSION_CONTRAT, label_predit
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from sous_axe_1_2_classification.donnees import charger_jeu
from sous_axe_1_2_classification.experiences import DOSSIER, FICHIER_HORS_PLI
from sous_axe_1_2_classification.modeles import FABRIQUES, creer_modele
from sous_axe_1_2_classification.persistance import sauvegarder

journal = configurer_journal("entrainement_final")


def predictions_validation(bloc: dict[str, Any], hors_pli: dict[str, Any], graine: str, ids: list[str]) -> dict[str, Any]:
    documents = []
    for doc_id in ids:
        score_image = hors_pli[bloc["image"]][graine][doc_id]
        score_texte = hors_pli[bloc["texte"]][graine][doc_id]
        fusion = bloc["poids_image"] * score_image + (1 - bloc["poids_image"]) * score_texte
        documents.append(
            {
                "doc_id": doc_id,
                "classification": {
                    "score_cnn": round(score_image, 6),
                    "score_texte": round(score_texte, 6),
                    "score_fusion": round(fusion, 6),
                    "seuil": round(bloc["seuil"], 6),
                    "label_predit": label_predit(fusion, bloc["seuil"]),
                    "modalites": ["image", "texte"],
                },
            }
        )
    return {
        "version_contrat": VERSION_CONTRAT,
        "jeu": "validation (pli 0 du développement)",
        "modeles": {"image": bloc["image"], "texte": bloc["texte"], "poids_image": bloc["poids_image"], "graine": int(graine)},
        "documents": documents,
    }


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--version", default="v0.5.0")
    arguments = analyseur.parse_args()
    torch.set_num_threads(4)
    config = charger_configuration()
    parametres = config.section("classification")
    graine = parametres["graines"][0]
    jeu = charger_jeu(config)
    empreintes: dict[str, dict[str, str]] = {}
    for nom in FABRIQUES:
        modele = creer_modele(nom, parametres, graine)
        modele.entrainer(jeu.images, jeu.textes, jeu.y)
        empreintes[nom] = sauvegarder(modele, config.chemin("modeles") / arguments.version / "classification" / nom)
        journal.info("%s entraîné sur %d documents", nom, len(jeu.y))
    ecrire_json(DOSSIER / f"empreintes_poids_{arguments.version}.json", empreintes)

    analyse = lire_json(DOSSIER / "analyse_classification.json")
    hors_pli = lire_json(FICHIER_HORS_PLI)
    decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")
    for paire in ("plan", "regle"):
        contenu = predictions_validation(analyse["fusion"][paire], hors_pli, str(graine), decoupage["validation"])
        ecrire_json(DOSSIER / f"predictions_validation_{paire}.json", contenu, schema="predictions")


if __name__ == "__main__":
    main()
