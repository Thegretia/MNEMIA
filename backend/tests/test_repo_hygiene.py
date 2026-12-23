"""MED-21 : le contrôle d'hygiène refuse un gros binaire et un notebook avec sorties, et laisse passer le reste."""

import importlib.util
import json
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("check_repo_hygiene", Path(__file__).parents[2] / "scripts" / "check_repo_hygiene.py")
assert SPEC is not None and SPEC.loader is not None
hygiene = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(hygiene)


def test_big_files_and_notebooks_with_outputs_are_refused(tmp_path):
    (tmp_path / "poids.pt").write_bytes(b"x" * (hygiene.MAX_OCTETS + 1))
    (tmp_path / "petit.bin").write_bytes(b"x" * 10)
    (tmp_path / "propre.ipynb").write_text(json.dumps({"cells": [{"cell_type": "code", "outputs": []}]}), encoding="utf-8")
    (tmp_path / "sale.ipynb").write_text(json.dumps({"cells": [{"cell_type": "code", "outputs": [{"text": "x"}]}]}), encoding="utf-8")

    problemes = hygiene.controler(["poids.pt", "petit.bin", "propre.ipynb", "sale.ipynb", "absent.txt"], tmp_path)
    assert len(problemes) == 2
    assert any(p.startswith("poids.pt") for p in problemes) and any(p.startswith("sale.ipynb") for p in problemes)
