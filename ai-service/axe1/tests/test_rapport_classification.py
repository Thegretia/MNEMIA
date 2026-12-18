"""Rapport de classification hors pli (tâche J2 de DILANGUE)."""

from __future__ import annotations

import numpy as np

from sous_axe_1_2_classification.rapport_classification import bloc_metriques, construire_rapport


def test_matrice_de_confusion() -> None:
    m = bloc_metriques(np.array([1, 1, 1, 0, 0]), np.array([1, 0, 1, 1, 0]))
    assert (m["vp"], m["fn"], m["fp"], m["vn"]) == (2, 1, 1, 1)
    assert m["matrice_confusion"]["reel_memoire"] == {"predit_memoire": 2, "predit_autre": 1}
    assert abs(m["rappel"] - 2 / 3) < 1e-9 and abs(m["precision"] - 2 / 3) < 1e-9


def test_rapport_complet_sur_un_jeu_simule() -> None:
    rng = np.random.default_rng(1)
    n = 200
    ids = [f"MNM-{i:06d}" for i in range(n)]
    y = rng.integers(0, 2, n)
    plis = np.arange(n) % 5
    types = np.where(np.arange(n) % 3 == 0, "scan", "numerique")
    image = np.clip(0.5 + 0.2 * (2 * y - 1) + rng.normal(0, 0.2, n), 0.01, 0.99)
    texte = np.clip(0.5 + 0.35 * (2 * y - 1) + rng.normal(0, 0.15, n), 0.01, 0.99)
    hors_pli = {
        "mobilenetv3": {g: dict(zip(ids, (image + rng.normal(0, 0.01, n)).clip(0.01, 0.99).tolist(), strict=True)) for g in ("11", "22")},
        "gru": {g: dict(zip(ids, texte.tolist(), strict=True)) for g in ("11", "22")},
    }
    rapport = construire_rapport(hors_pli, ids, y, plis, types, rappel_cible=0.9)
    assert set(rapport["configurations"]) == {"fusion", "texte_seul", "image_seule"}
    for bloc in rapport["configurations"].values():
        g = bloc["global"]
        assert g["vp"] + g["fn"] + g["fp"] + g["vn"] == n
        assert set(bloc["par_type"]) == {"numerique", "scan"}
        assert len(bloc["erreurs"]) == g["fp"] + g["fn"]
        assert all(e["erreur"] in ("faux positif", "faux négatif") for e in bloc["erreurs"])
    assert set(rapport["auc_par_graine"]["gru"]) == {"11", "22"}
