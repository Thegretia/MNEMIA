from pathlib import Path

import pytest

from sous_axe_1_3_detection.yolo.entrainement_reproductible import (
    charger_reglages,
    choisir_peripherique,
    decrire_environnement,
    trouver_point_de_reprise,
)


def test_peripherique_par_defaut() -> None:
    assert choisir_peripherique(None, True) == "0"
    assert choisir_peripherique(None, False) == "cpu"


def test_gpu_demande_sans_cuda_refuse() -> None:
    with pytest.raises(SystemExit):
        choisir_peripherique("0", False)
    assert choisir_peripherique("cpu", False) == "cpu"


def test_point_de_reprise(tmp_path: Path) -> None:
    assert trouver_point_de_reprise(tmp_path) is None
    (tmp_path / "weights").mkdir()
    (tmp_path / "weights" / "last.pt").write_bytes(b"x")
    assert trouver_point_de_reprise(tmp_path) == tmp_path / "weights" / "last.pt"


def test_surcharges_non_nulles_seulement(tmp_path: Path) -> None:
    config = tmp_path / "yolo.yaml"
    config.write_text("model: yolov8n.pt\nepochs: 100\nseed: 42\n", encoding="utf-8")
    modele, reglages = charger_reglages(config, {"epochs": 20, "seed": None})
    assert modele == "yolov8n.pt"
    assert reglages == {"epochs": 20, "seed": 42}


def test_environnement_contient_les_cles_attendues() -> None:
    environnement = decrire_environnement()
    for cle in ("python", "processeur", "coeurs_logiques", "ultralytics", "torch", "cuda_disponible"):
        assert cle in environnement
