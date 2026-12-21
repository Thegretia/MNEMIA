"""Lot témoin YOLO (sous-axe 1.3, tâche J1 de TCHATCHOUANG Aelle)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "sous_axe_1_3_detection/format_yolo/verifier_lot_temoin.py"


def test_lot_temoin_valide() -> None:
    resultat = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, check=False)
    assert resultat.returncode == 0, resultat.stdout + resultat.stderr
    assert "19 annotations, 0 erreur(s)" in resultat.stdout
