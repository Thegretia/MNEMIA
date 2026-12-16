"""Protocole de comparaison des modèles de classification (règles 4 et 5).

Trois protocoles, tous sur le développement :

- ``cv`` : validation croisée stratifiée groupée à 5 plis, 3 graines ;
- ``courbe`` : 25 % et 50 % de l'entraînement de chaque pli, première graine ;
- ``temporel`` : entraînement avant l'année de coupure, validation après, 3 graines.

Chaque exécution est ajoutée à ``executions.csv`` ; une exécution déjà présente
est sautée, ce qui permet de reprendre après une interruption ou un arrêt
pour dépassement de budget. Les probabilités hors pli sont conservées pour la
fusion.
"""

from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sklearn.metrics import average_precision_score, roc_auc_score

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from sous_axe_1_2_classification.donnees import JeuClassification, charger_jeu
from sous_axe_1_2_classification.modeles import FABRIQUES, creer_modele

DOSSIER = RACINE_AXE1 / "resultats" / "1_2_classification"
FICHIER_EXECUTIONS = DOSSIER / "executions.csv"
FICHIER_HORS_PLI = DOSSIER / "probabilites_hors_pli.json"
COLONNES = [
    "protocole",
    "modele",
    "graine",
    "pli",
    "fraction",
    "n_entrainement",
    "n_evaluation",
    "auc",
    "precision_moyenne",
    "temps_entrainement_s",
    "temps_inference_ms_par_doc",
]
journal = configurer_journal("experiences_classification")


def sous_echantillon(indices: np.ndarray, y: np.ndarray, fraction: float, graine: int) -> np.ndarray:
    """Tirage stratifié par classe d'une fraction des indices d'entraînement."""
    if fraction >= 1.0:
        return indices
    generateur = np.random.default_rng(graine)
    garde = []
    for classe in (0, 1):
        membres = indices[y[indices] == classe]
        n = max(2, round(fraction * len(membres)))
        garde.append(generateur.choice(membres, size=n, replace=False))
    return np.sort(np.concatenate(garde))


def _deja_fait() -> set[tuple[str, str, str, str, str]]:
    if not FICHIER_EXECUTIONS.exists():
        return set()
    with FICHIER_EXECUTIONS.open(encoding="utf-8") as flux:
        return {(r["protocole"], r["modele"], r["graine"], r["pli"], r["fraction"]) for r in csv.DictReader(flux)}


def _consigner(ligne: dict[str, Any]) -> None:
    nouveau = not FICHIER_EXECUTIONS.exists()
    with FICHIER_EXECUTIONS.open("a", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=COLONNES)
        if nouveau:
            ecrivain.writeheader()
        ecrivain.writerow(ligne)


def executer(
    jeu: JeuClassification,
    nom: str,
    parametres: dict[str, Any],
    graine: int,
    entrainement: np.ndarray,
    evaluation: np.ndarray,
    cle: tuple[str, str, str, str, str],
) -> np.ndarray:
    modele = creer_modele(nom, parametres, graine)
    debut = time.perf_counter()
    modele.entrainer(jeu.images[entrainement], [jeu.textes[i] for i in entrainement], jeu.y[entrainement])
    duree = time.perf_counter() - debut
    debut = time.perf_counter()
    probabilites = modele.predire(jeu.images[evaluation], [jeu.textes[i] for i in evaluation])
    inference = (time.perf_counter() - debut) / max(len(evaluation), 1)
    y = jeu.y[evaluation]
    _consigner(
        {
            "protocole": cle[0],
            "modele": nom,
            "graine": graine,
            "pli": cle[3],
            "fraction": cle[4],
            "n_entrainement": len(entrainement),
            "n_evaluation": len(evaluation),
            "auc": round(float(roc_auc_score(y, probabilites)), 6),
            "precision_moyenne": round(float(average_precision_score(y, probabilites)), 6),
            "temps_entrainement_s": round(duree, 3),
            "temps_inference_ms_par_doc": round(1000 * inference, 4),
        }
    )
    journal.info("%s %s graine %s pli %s fraction %s : %.1f s", cle[0], nom, graine, cle[3], cle[4], duree)
    return probabilites


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--protocoles", nargs="+", default=["cv", "courbe", "temporel"])
    analyseur.add_argument("--modeles", nargs="+", default=list(FABRIQUES))
    arguments = analyseur.parse_args()
    torch.set_num_threads(4)
    config = charger_configuration()
    parametres = config.section("classification")
    jeu = charger_jeu(config)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    fait = _deja_fait()
    hors_pli: dict[str, dict[str, dict[str, float]]] = lire_json(FICHIER_HORS_PLI) if FICHIER_HORS_PLI.exists() else {}
    plis = sorted(set(jeu.plis.tolist()))
    tous = np.arange(len(jeu.y))

    if "cv" in arguments.protocoles:
        for graine in parametres["graines"]:
            for nom in arguments.modeles:
                for pli in plis:
                    cle = ("cv", nom, str(graine), str(pli), "1.0")
                    if cle in fait:
                        continue
                    evaluation = tous[jeu.plis == pli]
                    p = executer(jeu, nom, parametres, graine, tous[jeu.plis != pli], evaluation, cle)
                    cible = hors_pli.setdefault(nom, {}).setdefault(str(graine), {})
                    cible.update({jeu.doc_ids[i]: round(float(v), 6) for i, v in zip(evaluation, p, strict=True)})
                    ecrire_json(FICHIER_HORS_PLI, hors_pli)
    if "courbe" in arguments.protocoles:
        graine = parametres["graines"][0]
        for fraction in parametres["fractions_courbe"]:
            if fraction >= 1.0:
                continue
            for nom in arguments.modeles:
                for pli in plis:
                    cle = ("courbe", nom, str(graine), str(pli), str(fraction))
                    if cle in fait:
                        continue
                    entrainement = sous_echantillon(tous[jeu.plis != pli], jeu.y, fraction, graine + pli)
                    executer(jeu, nom, parametres, graine, entrainement, tous[jeu.plis == pli], cle)
    if "temporel" in arguments.protocoles:
        decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")["temporel"]
        position = {d: i for i, d in enumerate(jeu.doc_ids)}
        entrainement = np.array(sorted(position[d] for d in decoupage["entrainement"]))
        evaluation = np.array(sorted(position[d] for d in decoupage["validation"]))
        for graine in parametres["graines"]:
            for nom in arguments.modeles:
                cle = ("temporel", nom, str(graine), "-", "1.0")
                if cle not in fait:
                    executer(jeu, nom, parametres, graine, entrainement, evaluation, cle)


def chemin_resultats() -> Path:
    return DOSSIER


if __name__ == "__main__":
    main()
