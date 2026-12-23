"""Limitation des fils de Tesseract sans effet sur PyTorch (régression du 18/12)."""

from __future__ import annotations

import os
import subprocess
import sys

from commun.config import RACINE_AXE1

PROGRAMME = """
import os
import numpy as np
import sous_axe_1_4_extraction.ocr as ocr
assert "OMP_THREAD_LIMIT" not in os.environ, "posée à l'import"
with ocr.fils_tesseract_limites():
    assert os.environ["OMP_THREAD_LIMIT"] == "1"
assert "OMP_THREAD_LIMIT" not in os.environ
from sous_axe_1_2_classification.modeles import creer_modele
modele = creer_modele("mobilenetv3", {"epoques_cnn": 1, "lot": 4, "taux_apprentissage_cnn": 0.001}, 0)
modele.entrainer(np.random.default_rng(0).integers(0, 255, (8, 64, 48), dtype=np.uint8), [""] * 8, np.array([0, 1] * 4))
print("ok")
"""


def test_import_de_l_ocr_puis_entrainement_torch_sans_blocage() -> None:
    env = {k: v for k, v in os.environ.items() if k != "OMP_THREAD_LIMIT"}
    resultat = subprocess.run(
        [sys.executable, "-c", PROGRAMME],
        cwd=RACINE_AXE1,
        env=env | {"PYTHONPATH": str(RACINE_AXE1)},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert resultat.returncode == 0, resultat.stderr[-2000:]
    assert resultat.stdout.strip().endswith("ok")
