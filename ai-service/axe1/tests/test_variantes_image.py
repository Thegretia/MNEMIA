"""Variantes de prétraitement et d'augmentation de la branche image (tâche J2 de TCHATCHOUANG)."""

from __future__ import annotations

import numpy as np
import pytest
import torch

from sous_axe_1_2_classification.variantes_image import Variante, augmenter, binariser, creer_reseau, evaluer, standardiser, tenseur


def _images(n: int = 20) -> np.ndarray:
    rng = np.random.default_rng(0)
    return rng.integers(150, 255, size=(n, 64, 48), dtype=np.uint8)


def test_pretraitements_gardent_la_forme() -> None:
    images = _images()
    for sortie in (standardiser(images), binariser(images)):
        assert sortie.shape == images.shape and sortie.dtype == np.uint8
    assert set(np.unique(binariser(images))) <= {0, 255}
    moyennes = standardiser(images).reshape(len(images), -1).mean(axis=1)
    assert np.allclose(moyennes, 128, atol=2)


def test_augmentation_deterministe_a_graine_fixe() -> None:
    lot = tenseur(_images(4))
    a = augmenter(lot, torch.Generator().manual_seed(3))
    b = augmenter(lot, torch.Generator().manual_seed(3))
    assert a.shape == lot.shape and torch.equal(a, b) and not torch.equal(a, lot)


def test_imagenet_sans_poids_refuse() -> None:
    with pytest.raises(ValueError):
        creer_reseau(Variante("imagenet_gele", gele_imagenet=True), None)


def test_evaluation_par_pli() -> None:
    images = _images(30)
    y = np.array([0, 1] * 15)
    images[y == 1, :10, :] = 0  # bande noire en haut des « mémoires » : signal visuel simple
    plis = np.arange(30) % 3
    bloc = evaluer(Variante("test", epoques=1), images, y, plis, lot=8, graine=11, poids_imagenet=None)
    assert set(bloc["auc_par_pli"]) == {"0", "1", "2"}
    assert all(0.0 <= v <= 1.0 for v in bloc["auc_par_pli"].values())
