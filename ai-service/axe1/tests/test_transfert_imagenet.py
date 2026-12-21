"""Branche image en transfert : assemblage, chargement vérifié par empreinte, prédiction par chemin.

Les poids ImageNet ne sont pas téléchargés : le préentraînement est remplacé par une
initialisation aléatoire, ce qui suffit à vérifier la mécanique.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import numpy as np
import pytest
import torch
from PIL import Image
from torch import nn

from commun.hachage import sha256_fichier
from sous_axe_1_2_classification import branche_image_mobilenetv3 as bim
from sous_axe_1_2_classification import transfert_imagenet as ti
from sous_axe_1_2_classification.persistance import ErreurEmpreinte, charger


@pytest.fixture(autouse=True)
def sans_telechargement(monkeypatch: pytest.MonkeyPatch) -> None:
    origine = bim.build_model
    monkeypatch.setattr(bim, "build_model", lambda pretrained=True, unfreeze_last=0: origine(False, unfreeze_last))


def _poids(dossier: Path) -> dict[str, str]:
    dossier.mkdir(parents=True)
    torch.manual_seed(0)
    torch.save(bim.build_model(False).state_dict(), dossier / ti.FICHIER_POIDS)
    config = {"img_size": [64, 48], "mean": bim.MEAN, "std": bim.STD}
    (dossier / ti.FICHIER_CONFIG).write_text(json.dumps(config), encoding="utf-8")
    return {f: sha256_fichier(dossier / f) for f in (ti.FICHIER_POIDS, ti.FICHIER_CONFIG)}


def test_assembler_reprend_les_blocs_et_la_tete() -> None:
    modele = bim.build_model(False, 2)
    partie = bim._PartieEntrainable(modele, 2)
    complet = ti.assembler(partie, 2)
    assert complet.classifier is partie.classifier
    dernier = dict(complet.named_modules())[f"features.{len(list(cast(nn.Module, complet.features).children())) - 1}"]
    assert dernier is list(cast(nn.Module, partie.blocs).children())[-1]
    assert not complet.training


def test_chargement_et_prediction_par_chemin(tmp_path: Path) -> None:
    dossier = tmp_path / "mobilenetv3_imagenet"
    empreintes = _poids(dossier)
    modele = charger("mobilenetv3_imagenet", {}, dossier, empreintes)
    page = tmp_path / "page.png"
    Image.new("RGB", (124, 175), "white").save(page)
    scores = modele.predire_chemins([page, tmp_path / "absente.png"])  # type: ignore[attr-defined]
    assert 0.0 <= scores[0] <= 1.0 and np.isnan(scores[1])
    with pytest.raises(NotImplementedError):
        modele.predire(np.zeros((1, 2, 2)), [""])


def test_poids_modifies_refuses(tmp_path: Path) -> None:
    dossier = tmp_path / "m"
    empreintes = _poids(dossier)
    (dossier / ti.FICHIER_CONFIG).write_text("{}", encoding="utf-8")
    with pytest.raises(ErreurEmpreinte):
        charger("mobilenetv3_imagenet", {}, dossier, empreintes)
