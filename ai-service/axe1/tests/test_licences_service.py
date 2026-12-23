"""Le pipeline livré ne charge aucun paquet sous AGPL-3.0 (docs/licences.md, règle 6 des décisions)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from commun.config import RACINE_AXE1

SCRIPT = """
import sys
from pathlib import Path
from reportlab.pdfgen import canvas
from commun.config import charger_configuration
from integration_recette.pipeline import executer
dossier = Path(sys.argv[1])
pdf = dossier / "MNM-350001.pdf"
page = canvas.Canvas(str(pdf))
page.drawString(100, 700, "Mémoire de master, année académique 2024-2025, présenté par EXEMPLE Alpha")
page.save()
print(executer([pdf], dossier / "sorties", charger_configuration(), "v1.0.0", alimenter_file=False)["documents"])
print(sorted({"pymupdf", "fitz", "ultralytics"} & set(sys.modules)))
"""


def test_version_par_defaut_sans_paquet_agpl(tmp_path: Path) -> None:
    environnement = {**os.environ, "MNEMIA_AXE1_DONNEES": str(tmp_path / "donnees")}
    sortie = subprocess.run(
        [sys.executable, "-c", SCRIPT, str(tmp_path)], cwd=RACINE_AXE1, env=environnement, capture_output=True, text=True, check=True
    )
    assert sortie.stdout.split("\n")[:2] == ["1", "[]"]
