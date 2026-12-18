"""Stabilité du score du GRU sous bruit injecté dans le texte (tâche J2 de MATOUKAM, partie mesure).

Le GRU entraîné par ``entrainer_gru.py`` note les 98 documents de validation,
d'abord sur leur texte réel, puis sur des versions abîmées : substitution de
caractères (erreurs d'OCR), suppression de mots, texte tronqué, casse et
accents perdus. Pour chaque perturbation : AUC, rappel et précision au seuil
0,5, écart moyen et maximal du score. Le bruit est tiré avec une graine fixe.

Usage : ``python -m sous_axe_1_2_classification.robustesse_gru [--version v0.6.0]``
"""

from __future__ import annotations

import argparse
import string
import unicodedata
from collections.abc import Callable
from typing import Any

import numpy as np
from sklearn.metrics import roc_auc_score

from commun.config import charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.metriques import metriques_binaires
from sous_axe_1_2_classification.donnees import charger_jeu
from sous_axe_1_2_classification.experiences import DOSSIER
from sous_axe_1_2_classification.persistance import charger

GRAINE = 20261218
CARACTERES_OCR = string.ascii_letters + "0123456789|/\\.,;:-_~^'\"!?€$#"


def substituer(texte: str, taux: float, generateur: np.random.Generator) -> str:
    """Remplace chaque caractère non blanc avec la probabilité ``taux`` (erreur d'OCR)."""
    return "".join(
        c if c.isspace() or generateur.random() >= taux else CARACTERES_OCR[generateur.integers(len(CARACTERES_OCR))] for c in texte
    )


def supprimer_mots(texte: str, taux: float, generateur: np.random.Generator) -> str:
    return " ".join(m for m in texte.split() if generateur.random() >= taux)


def tronquer(texte: str, part_gardee: float) -> str:
    mots = texte.split()
    return " ".join(mots[: int(len(mots) * part_gardee)])


def sans_accents_majuscules(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texte) if not unicodedata.combining(c)).upper()


def perturbations(generateur: np.random.Generator) -> dict[str, Callable[[str], str]]:
    return {
        "substitution_2pc": lambda t: substituer(t, 0.02, generateur),
        "substitution_5pc": lambda t: substituer(t, 0.05, generateur),
        "substitution_10pc": lambda t: substituer(t, 0.10, generateur),
        "substitution_20pc": lambda t: substituer(t, 0.20, generateur),
        "mots_supprimes_10pc": lambda t: supprimer_mots(t, 0.10, generateur),
        "mots_supprimes_30pc": lambda t: supprimer_mots(t, 0.30, generateur),
        "moitie_du_texte": lambda t: tronquer(t, 0.5),
        "premier_quart": lambda t: tronquer(t, 0.25),
        "majuscules_sans_accents": sans_accents_majuscules,
    }


def mesurer(y: np.ndarray, reference: np.ndarray, scores: np.ndarray) -> dict[str, Any]:
    ecart = np.abs(scores - reference)
    return {
        "auc": float(roc_auc_score(y, scores)),
        "au_seuil_0_5": metriques_binaires(y.tolist(), (scores >= 0.5).astype(int).tolist()).__dict__,
        "ecart_moyen_score": float(ecart.mean()),
        "ecart_max_score": float(ecart.max()),
        "decisions_changees": int(((scores >= 0.5) != (reference >= 0.5)).sum()),
    }


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--version", default="v0.6.0")
    arguments = analyseur.parse_args()
    config = charger_configuration()
    parametres = config.section("classification")
    rapport_gru = lire_json(DOSSIER / f"gru_{arguments.version}.json")
    dossier = config.chemin("modeles") / arguments.version / "classification" / "gru"
    modele = charger("gru", parametres, dossier, rapport_gru["fichiers_hors_depot"]["sha256"])
    jeu = charger_jeu(config)
    val = np.flatnonzero(jeu.plis == 0)
    textes, y, images = [jeu.textes[i] for i in val], jeu.y[val], jeu.images[val]
    reference = modele.predire(images, textes)
    generateur = np.random.default_rng(GRAINE)
    resultats: dict[str, Any] = {
        "version": arguments.version,
        "documents": len(val),
        "graine_bruit": GRAINE,
        "reference": mesurer(y, reference, reference),
    }
    for nom, abimer in perturbations(generateur).items():
        resultats[nom] = mesurer(y, reference, modele.predire(images, [abimer(t) for t in textes]))
    ecrire_json(DOSSIER / f"robustesse_gru_{arguments.version}.json", resultats)
    for nom, bloc in resultats.items():
        if isinstance(bloc, dict):
            seuil = bloc["au_seuil_0_5"]
            print(f"{nom:26s} AUC {bloc['auc']:.3f} rappel {seuil['rappel']:.3f} précision {seuil['precision']:.3f}", end=" ")
            print(f"décisions changées {bloc['decisions_changees']}")


if __name__ == "__main__":
    main()
