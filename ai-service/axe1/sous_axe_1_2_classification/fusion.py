"""Fusion calibrée des branches image (MobileNetV3) et texte (GRU), seuil motivé (tâche J2 d'EVENGUE).

Méthode, entièrement sur le développement (le test scellé n'est jamais lu) :

1. calibration de chaque branche par régression de Platt sur le logit du score,
   ajustée hors pli : les scores calibrés du pli k viennent d'un calibrateur
   appris sur les quatre autres plis ;
2. fusion ``p = w * p_image + (1 - w) * p_texte`` des probabilités calibrées.
   Le poids w est choisi sur une grille par validation croisée imbriquée en
   minimisant la perte logarithmique : l'AUC vaut 1,0 pour le texte sur ce
   corpus et ne départage pas les poids, la perte logarithmique le fait ;
3. seuil : précision maximale parmi les seuils qui atteignent le rappel de
   réglage (0,90, au-dessus de l'objectif O1 de 0,85), choisi lui aussi hors pli
   pour mesurer honnêtement, puis sur tout le développement pour l'inférence.
   Seuils de repli pour l'image seule et le texte seul, par la même règle.

Les probabilités hors pli viennent de ``experiences.py``
(``probabilites_hors_pli.json``), moyennées sur les trois graines.

Usage : ``python -m sous_axe_1_2_classification.fusion`` depuis ``ai-service/axe1``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

from commun.config import charger_configuration
from commun.contrats import cible_label
from commun.fichiers_json import ecrire_json, lire_json
from commun.metriques import choisir_seuil, metriques_binaires
from sous_axe_1_2_classification.experiences import DOSSIER, FICHIER_HORS_PLI

GRILLE_POIDS: tuple[float, ...] = tuple(round(0.05 * k, 2) for k in range(21))
EPS = 1e-6
FICHIER_FUSION = DOSSIER / "fusion_calibree.json"


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


@dataclass
class Platt:
    """p_calibré = sigmoïde(a * logit(p) + b)."""

    a: float = 1.0
    b: float = 0.0

    def ajuster(self, scores: np.ndarray, y: np.ndarray) -> Platt:
        if len(np.unique(y)) < 2:
            return self
        modele = LogisticRegression(C=1e4, max_iter=1000).fit(logit(scores).reshape(-1, 1), y)
        self.a, self.b = float(modele.coef_[0, 0]), float(modele.intercept_[0])
        return self

    def appliquer(self, scores: np.ndarray) -> np.ndarray:
        return 1.0 / (1.0 + np.exp(-(self.a * logit(scores) + self.b)))


def calibrer_hors_pli(scores: np.ndarray, y: np.ndarray, plis: np.ndarray) -> np.ndarray:
    sortie = np.empty_like(scores, dtype=float)
    for pli in np.unique(plis):
        cible, apprentissage = plis == pli, plis != pli
        sortie[cible] = Platt().ajuster(scores[apprentissage], y[apprentissage]).appliquer(scores[cible])
    return sortie


def fusionner(p_image: np.ndarray, p_texte: np.ndarray, poids: float) -> np.ndarray:
    return poids * p_image + (1 - poids) * p_texte


def perte(y: np.ndarray, p: np.ndarray) -> float:
    return float(log_loss(y, np.clip(p, EPS, 1 - EPS), labels=[0, 1]))


def choisir_poids(
    p_image: np.ndarray, p_texte: np.ndarray, y: np.ndarray, grille: Sequence[float] = GRILLE_POIDS
) -> tuple[float, dict[str, float]]:
    """Poids de perte logarithmique minimale ; à égalité, le plus petit poids de l'image (modèle le plus simple)."""
    courbe = {f"{w:.2f}": perte(y, fusionner(p_image, p_texte, float(w))) for w in grille}
    meilleur = min(grille, key=lambda w: (round(courbe[f"{w:.2f}"], 9), w))
    return float(meilleur), courbe


def erreur_calibration(y: np.ndarray, p: np.ndarray, classes: int = 10) -> float:
    """ECE : écart moyen pondéré entre confiance et fréquence observée, sur des classes de largeur égale."""
    bornes = np.linspace(0, 1, classes + 1)
    indices = np.clip(np.digitize(p, bornes[1:-1]), 0, classes - 1)
    total = 0.0
    for k in range(classes):
        masque = indices == k
        if masque.any():
            total += masque.mean() * abs(float(p[masque].mean()) - float(y[masque].mean()))
    return float(total)


def resume_probabilites(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
    return {
        "auc": float(roc_auc_score(y, p)),
        "perte_log": perte(y, p),
        "brier": float(brier_score_loss(y, p)),
        "ece": erreur_calibration(y, p),
    }


def decisions_imbriquees(
    p_image: np.ndarray, p_texte: np.ndarray, y: np.ndarray, plis: np.ndarray, rappel_cible: float, poids_fixe: float | None = None
) -> tuple[np.ndarray, np.ndarray, dict[str, float]]:
    """Poids (sauf ``poids_fixe``) et seuil appris sur quatre plis, appliqués au cinquième."""
    fusion = np.empty_like(p_image, dtype=float)
    decisions = np.empty_like(y)
    poids_par_pli: dict[str, float] = {}
    for pli in np.unique(plis):
        cible, apprentissage = plis == pli, plis != pli
        poids = poids_fixe if poids_fixe is not None else choisir_poids(p_image[apprentissage], p_texte[apprentissage], y[apprentissage])[0]
        seuil = choisir_seuil(fusionner(p_image[apprentissage], p_texte[apprentissage], poids), y[apprentissage], rappel_cible)
        fusion[cible] = fusionner(p_image[cible], p_texte[cible], poids)
        decisions[cible] = (fusion[cible] >= seuil).astype(int)
        poids_par_pli[str(int(pli))] = poids
    return fusion, decisions, poids_par_pli


def evaluer_imbrique(p_image: np.ndarray, p_texte: np.ndarray, y: np.ndarray, plis: np.ndarray, rappel_cible: float) -> dict[str, Any]:
    """Mesure sans optimisme : rien de ce qui décide d'un pli n'a vu ce pli."""
    fusion, decisions, poids_par_pli = decisions_imbriquees(p_image, p_texte, y, plis, rappel_cible)
    return {
        "poids_par_pli": poids_par_pli,
        "probabilites": resume_probabilites(y, fusion),
        "decisions": metriques_binaires(y.tolist(), decisions.tolist()).__dict__,
    }


def construire(scores_image: np.ndarray, scores_texte: np.ndarray, y: np.ndarray, plis: np.ndarray, rappel_cible: float) -> dict[str, Any]:
    p_image = calibrer_hors_pli(scores_image, y, plis)
    p_texte = calibrer_hors_pli(scores_texte, y, plis)
    poids, courbe = choisir_poids(p_image, p_texte, y)
    fusion = fusionner(p_image, p_texte, poids)
    seuils = {
        "fusion": choisir_seuil(fusion, y, rappel_cible),
        "image_seule": choisir_seuil(p_image, y, rappel_cible),
        "texte_seul": choisir_seuil(p_texte, y, rappel_cible),
    }
    calibrateurs = {"image": Platt().ajuster(scores_image, y).__dict__, "texte": Platt().ajuster(scores_texte, y).__dict__}
    return {
        "methode": "Platt hors pli par branche, moyenne pondérée, poids par perte logarithmique, seuil au rappel de réglage",
        "rappel_reglage": rappel_cible,
        "calibrateurs": calibrateurs,
        "poids_image": poids,
        "seuils": seuils,
        "courbe_poids_perte_log": courbe,
        "avant_calibration": {"image": resume_probabilites(y, scores_image), "texte": resume_probabilites(y, scores_texte)},
        "apres_calibration": {"image": resume_probabilites(y, p_image), "texte": resume_probabilites(y, p_texte)},
        "fusion_hors_pli_au_seuil": metriques_binaires(y.tolist(), (fusion >= seuils["fusion"]).astype(int).tolist()).__dict__,
        "image_seule_hors_pli_au_seuil": metriques_binaires(y.tolist(), (p_image >= seuils["image_seule"]).astype(int).tolist()).__dict__,
        "texte_seul_hors_pli_au_seuil": metriques_binaires(y.tolist(), (p_texte >= seuils["texte_seul"]).astype(int).tolist()).__dict__,
        "imbrique": evaluer_imbrique(p_image, p_texte, y, plis, rappel_cible),
    }


def scores_moyens(hors_pli: dict[str, Any], modele: str, ids: list[str]) -> np.ndarray:
    graines = hors_pli[modele]
    return np.array([np.mean([graines[g][d] for g in graines]) for d in ids])


def main() -> None:
    config = charger_configuration()
    parametres = config.section("classification")
    decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")
    documents = {d["doc_id"]: d for d in lire_json(config.chemin("manifeste"))["documents"]}
    ids = sorted(decoupage["plis"])
    y = np.array([cible_label(documents[d]["label"]) for d in ids])
    plis = np.array([int(decoupage["plis"][d]) for d in ids])
    hors_pli = lire_json(FICHIER_HORS_PLI)
    image = parametres.get("branche_image", "mobilenetv3")
    resultat = construire(
        scores_moyens(hors_pli, image, ids), scores_moyens(hors_pli, "gru", ids), y, plis, parametres["rappel_cible_reglage"]
    )
    resultat |= {"branches": {"image": image, "texte": "gru"}, "documents": len(ids), "memoires": int(y.sum())}
    ecrire_json(FICHIER_FUSION, resultat)
    print(f"poids image {resultat['poids_image']}, seuils {resultat['seuils']}")
    print(f"imbriqué : {resultat['imbrique']['decisions']}")


if __name__ == "__main__":
    main()
