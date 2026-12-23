"""Le modèle de repli (pickle) n'est ouvert qu'après contrôle de son empreinte SHA-256."""

import importlib.util
import pickle
from pathlib import Path

import pytest

CHEMIN = Path(__file__).resolve().parents[1] / "sous_axe_1_3_detection" / "repli" / "regression_zones.py"


@pytest.fixture(scope="module")
def repli():
    spec = importlib.util.spec_from_file_location("regression_zones_test", CHEMIN)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ecrire(tmp_path: Path, repli) -> Path:
    modele = tmp_path / "repli.pkl"
    modele.write_bytes(pickle.dumps({"pretrained": False}))
    (tmp_path / "repli.pkl.sha256").write_text(repli._sha256(modele) + "\n", encoding="utf-8")
    return modele


def test_modele_intact_charge(tmp_path, repli):
    assert repli.charger_modele(ecrire(tmp_path, repli)) == {"pretrained": False}


def test_modele_modifie_refuse(tmp_path, repli):
    modele = ecrire(tmp_path, repli)
    modele.write_bytes(pickle.dumps({"pretrained": True}))
    with pytest.raises(SystemExit, match="empreinte"):
        repli.charger_modele(modele)


def test_modele_sans_empreinte_refuse(tmp_path, repli):
    modele = ecrire(tmp_path, repli)
    (tmp_path / "repli.pkl.sha256").unlink()
    with pytest.raises(SystemExit, match="absente"):
        repli.charger_modele(modele)
