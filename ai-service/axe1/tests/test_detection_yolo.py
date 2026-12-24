"""Tests rapides du sous-axe 1.3 (sans entraînement) : pytest axe1-donnees-ia/tests/test_detection.py"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

DET = Path(__file__).resolve().parents[1] / "sous_axe_1_3_detection" / "yolo"
sys.path.insert(0, str(DET))

from common import CLASSES, iou_xywh, xywh_to_yolo  # noqa: E402
from contract_to_yolo import convert  # noqa: E402
from eval_map import evaluate  # noqa: E402


def test_ordre_des_classes_fige():
    assert CLASSES == ["titre", "auteurs", "encadrants", "annee"]


def test_conversion_yolo():
    assert xywh_to_yolo([100, 200, 300, 100], 1000, 1000) == pytest.approx((0.25, 0.25, 0.3, 0.1))
    # une boîte qui déborde est bornée à l'image
    assert xywh_to_yolo([-10, 0, 20, 10], 100, 100) == pytest.approx((0.05, 0.05, 0.1, 0.1))


def test_iou():
    assert iou_xywh([0, 0, 10, 10], [0, 0, 10, 10]) == 1
    assert iou_xywh([0, 0, 10, 10], [20, 20, 5, 5]) == 0
    assert iou_xywh([0, 0, 10, 10], [5, 0, 10, 10]) == pytest.approx(1 / 3)


@pytest.fixture(scope="module")
def toy(tmp_path_factory):
    out = tmp_path_factory.mktemp("toy")
    subprocess.run([sys.executable, str(DET / "make_toy_dataset.py"), "--out", str(out), "--n", "10"], check=True)
    return out


def test_contract_to_yolo(toy, tmp_path):
    stats = convert(toy / "annotations.json", toy / "splits", toy / "pages", tmp_path / "yolo", copy=True)
    assert stats["pages"]["train"] == 8 and stats["pages"]["val"] == 2
    for lbl in (tmp_path / "yolo" / "labels" / "train").glob("*.txt"):
        for line in lbl.read_text().splitlines():
            c, *v = line.split()
            assert 0 <= int(c) < 4 and all(0 <= float(x) <= 1 for x in v)
    assert (tmp_path / "yolo" / "data.yaml").exists()


def test_map_parfaite_et_vide(toy, tmp_path):
    ann = json.loads((toy / "annotations.json").read_text())
    parfait = [{"doc_id": e["doc_id"], "boites": [dict(b, score=0.9) for b in e["boites"]]} for e in ann]
    (tmp_path / "p.json").write_text(json.dumps(parfait))
    assert evaluate(toy / "annotations.json", tmp_path / "p.json", None)["map50"] > 0.99
    (tmp_path / "v.json").write_text(json.dumps([{"doc_id": e["doc_id"], "boites": []} for e in ann]))
    assert evaluate(toy / "annotations.json", tmp_path / "v.json", None)["map50"] == 0


def test_label_studio_vers_contrat():
    from ls_to_contract import convert as ls_convert, split_by_source
    res = [{"id": "a", "type": "rectanglelabels", "original_width": 1000, "original_height": 2000,
            "value": {"x": 10, "y": 5, "width": 50, "height": 10, "rectanglelabels": ["titre"]}},
           {"id": "a", "type": "textarea", "value": {"text": ["UN TITRE"]}}]
    ann, _ = ls_convert([{"data": {"doc_id": "S001_p001"}, "annotations": [{"result": res}]}])
    assert ann == [{"doc_id": "S001_p001", "largeur": 1000, "hauteur": 2000,
                    "boites": [{"label": "titre", "bbox": [100, 100, 500, 200], "texte": "UN TITRE"}]}]
    s = split_by_source([f"S{i:03d}_p001" for i in range(20)], seed=42)
    assert [len(s[k]) for k in ("train", "val", "test")] == [14, 3, 3]
