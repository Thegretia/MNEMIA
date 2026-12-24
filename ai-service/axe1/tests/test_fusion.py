"""Fusion calibrée CNN + GRU et choix du seuil (tâche J2 d'EVENGUE)."""

from __future__ import annotations

import numpy as np
import pytest

from sous_axe_1_2_classification.fusion import Platt, calibrer_hors_pli, choisir_poids, construire, erreur_calibration, fusionner
from sous_axe_1_2_classification.inference_classification import ParametresDecision, calibrer, decider


def _jeu(n: int = 400, graine: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Deux branches bruitées et mal calibrées ; l'image et le texte apportent chacun une part de l'information."""
    rng = np.random.default_rng(graine)
    y = rng.integers(0, 2, n)
    image = 1 / (1 + np.exp(-(1.2 * (2 * y - 1) + rng.normal(0, 1.4, n))))
    texte = 1 / (1 + np.exp(-(3.0 * (2 * y - 1) + rng.normal(0, 2.5, n))))
    texte = np.clip(texte**0.3, 0, 1)  # trop confiant vers 1 : à recalibrer
    plis = np.arange(n) % 5
    return image, texte, y, plis


def test_platt_reduit_l_erreur_de_calibration() -> None:
    _, texte, y, plis = _jeu()
    calibre = calibrer_hors_pli(texte, y, plis)
    assert erreur_calibration(y, calibre) < erreur_calibration(y, texte)


def test_platt_identite_par_defaut_et_classe_unique() -> None:
    scores = np.array([0.2, 0.7])
    assert np.allclose(Platt().appliquer(scores), scores, atol=1e-6)
    assert Platt().ajuster(scores, np.array([1, 1])).a == 1.0


def test_poids_extremes() -> None:
    y = np.array([0, 0, 1, 1])
    parfait, bruit = np.array([0.01, 0.02, 0.98, 0.99]), np.array([0.6, 0.4, 0.5, 0.45])
    assert choisir_poids(parfait, bruit, y)[0] == 1.0
    assert choisir_poids(bruit, parfait, y)[0] == 0.0


def test_fusion_utile_quand_les_branches_se_completent() -> None:
    image, texte, y, plis = _jeu()
    resultat = construire(image, texte, y, plis, rappel_cible=0.9)
    assert 0.0 < resultat["poids_image"] < 1.0
    fusion = resultat["imbrique"]["probabilites"]["perte_log"]
    assert fusion <= resultat["apres_calibration"]["texte"]["perte_log"] + 1e-9
    assert resultat["imbrique"]["decisions"]["rappel"] >= 0.85


def test_seuil_atteint_le_rappel_de_reglage() -> None:
    image, texte, y, plis = _jeu(graine=3)
    resultat = construire(image, texte, y, plis, rappel_cible=0.9)
    assert resultat["fusion_hors_pli_au_seuil"]["rappel"] >= 0.9
    assert set(resultat["seuils"]) == {"fusion", "image_seule", "texte_seul"}


def test_decision_applique_la_calibration_avant_la_fusion() -> None:
    platt = (2.0, -1.0)
    p = ParametresDecision(poids_image=0.25, seuil=0.5, seuil_image_seule=0.4, platt_image=platt, platt_texte=platt)
    bloc = decider(0.7, 0.6, p)
    attendu = fusionner(np.array(calibrer(0.7, platt)), np.array(calibrer(0.6, platt)), 0.25)
    assert bloc["score_fusion"] == pytest.approx(float(attendu), abs=1e-4)
    assert calibrer(0.3, (1.0, 0.0)) == 0.3
