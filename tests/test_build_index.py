import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "ai-service" / "classification"))
from build_index import construire  # noqa: E402

SOURCE = RACINE / "ai-service" / "classification" / "exemples"


def test_index_complet_et_unique():
    lignes = construire(SOURCE, {})
    ids = [l["doc_id"] for l in lignes]
    assert ids and len(ids) == len(set(ids))
    assert all(l["texte"] and len(l["sha256_image"]) == 64 for l in lignes)


def test_split_reporte():
    lignes = construire(SOURCE, {"SYN-MEM-0001": "train"})
    assert lignes[0]["split"] == "train"


def test_source_absente(tmp_path):
    with pytest.raises(FileNotFoundError):
        construire(tmp_path, {})
