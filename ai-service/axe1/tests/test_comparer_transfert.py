"""Comparaison du transfert ImageNet : 15 mesures appariées, règle 4.2, fusion avec le GRU."""

from __future__ import annotations

import numpy as np
import pytest

from sous_axe_1_2_classification.comparer_transfert import appliquer_regle_image, auc_15_mesures, comparer_transfert

GRAINES = ("11", "22", "33")


def _jeu(n: int = 100) -> tuple[dict[str, int], dict[str, int]]:
    ids = [f"MNM-{i:06d}" for i in range(1, n + 1)]
    y = {d: i % 2 for i, d in enumerate(ids)}
    plis = {d: i % 5 for i, d in enumerate(ids)}
    return y, plis


def _scores(y: dict[str, int], bruit: float, graine: int) -> dict[str, dict[str, float]]:
    rng = np.random.default_rng(graine)
    return {g: {d: float(np.clip(0.5 * y[d] + 0.25 + rng.normal(0, bruit), 0, 1)) for d in y} for g in GRAINES}


def _executions(scores: dict[str, dict[str, float]], y: dict[str, int], plis: dict[str, int], modele: str) -> list[dict[str, str]]:
    return [
        {"protocole": "cv", "modele": modele, "fraction": "1.0", "graine": g, "pli": p, "auc": str(v)}
        for (g, p), v in auc_15_mesures(scores, y, plis).items()
    ]


def test_quinze_mesures_et_regle() -> None:
    y, plis = _jeu()
    bon, faible = _scores(y, 0.05, 1), _scores(y, 0.6, 2)
    assert len(auc_15_mesures(bon, y, plis)) == 15
    autres = {"pixels_lr": faible, "gru": _scores(y, 0.01, 3)}
    resultat = comparer_transfert(bon, autres, _executions(faible, y, plis, "pixels_lr"), y, plis, 0.9)
    test = resultat["comparaisons"]["mobilenetv3_imagenet_contre_pixels_lr"]
    assert test["n"] == 15 and test["difference_moyenne"] > 0
    assert resultat["regle_4_2"]["retenu_par_defaut"] is (test["p"] < 0.05)
    assert 0.0 <= resultat["fusion_plan_gru"]["poids_image"] <= 1.0 and resultat["test_scelle_utilise"] is False


def test_regle_non_significative_ou_negative() -> None:
    assert appliquer_regle_image({"difference_moyenne": 0.1, "p": 0.2}) is False
    assert appliquer_regle_image({"difference_moyenne": -0.1, "p": 0.001}) is False
    assert appliquer_regle_image({"difference_moyenne": 0.1, "p": 0.01}) is True


def test_documents_manquants_refuses() -> None:
    y, plis = _jeu()
    bon = _scores(y, 0.05, 1)
    incomplet = {g: dict(list(s.items())[:-1]) for g, s in bon.items()}
    with pytest.raises(ValueError, match="sans score"):
        comparer_transfert(incomplet, {"pixels_lr": bon, "gru": bon}, [], y, plis, 0.9)
