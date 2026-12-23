"""Préparation OCR des scans (sous-axe 1.1, tâche J1 de MATOUKAM CHOMSEM Mary)."""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pymupdf
import pytest
from PIL import Image, ImageDraw, ImageFont

from sous_axe_1_1_corpus.controles.verifier_scans_ocr import pick, predit_memoire, quality, verdict

SCRIPT = Path(__file__).resolve().parents[1] / "sous_axe_1_1_corpus/controles/verifier_scans_ocr.py"


def test_verdict() -> None:
    bonne = {"w": 2480, "h": 3508, "sharp": 900.0, "contrast": 70.0, "skew": 0.0, "ink": 0.05}
    assert verdict(bonne, 92.0, 120) == ("OUI", [])
    floue = {**bonne, "sharp": 40.0, "contrast": 25.0}
    statut, problemes = verdict(floue, 70.0, 80)
    assert statut == "LIMITE" and "flou" in problemes and "contraste faible" in problemes
    assert verdict(bonne, 40.0, 5)[0] == "NON"
    assert verdict({**bonne, "sharp": 10.0}, 90.0, 50)[0] == "OUI", "OCR fiable : alertes image seulement informatives"


def test_mentions_du_memoire() -> None:
    assert predit_memoire("MÉMOIRE présenté en vue de l'obtention du diplôme de Master")
    assert predit_memoire("Travail présenté en vue de l’obtention du Master en génie civil")
    assert not predit_memoire("Rapport de stage, Master Informatique. Université de Démonstration, encadré par Dr X")
    assert not predit_memoire("Projet tutoré, Licence 3. École nationale, thème : réseaux")


def test_directeur_de_memoire_ne_fait_pas_un_memoire() -> None:
    assert not predit_memoire("PROJET TUTORÉ, Licence Physique\nDirecteur de mémoire :\nPr MÉWA")
    assert not predit_memoire("Rapport de stage\nDirectrice de mémoire : Dr X")
    assert predit_memoire("Mémoire de fin d'études\nDirecteur de mémoire : Pr Y")


def test_quality_et_champs() -> None:
    gris = np.full((1200, 900), 255, dtype=np.uint8)
    gris[200:220, 100:800] = 0
    q = quality(gris)
    assert (q["w"], q["h"]) == (900, 1200) and q["ink"] > 0 and q["sharp"] > 0
    assert abs(q["skew"]) <= 0.5, "une page droite n'est pas déclarée inclinée"
    assert pick({"chemin_relatif": "a.pdf", "label": "memoire"}, "path") == "a.pdf"
    assert pick({"doc_id": "MNM-000001"}, "id") == "MNM-000001"


@pytest.mark.skipif(shutil.which("pdftoppm") is None or shutil.which("tesseract") is None, reason="poppler ou tesseract absent")
def test_rapport_de_bout_en_bout(tmp_path: Path) -> None:
    image = Image.new("L", (1654, 2339), 255)
    dessin = ImageDraw.Draw(image)
    police = ImageFont.load_default(size=56)
    for i, ligne in enumerate(
        ["MEMOIRE DE MASTER", "Universite de Demonstration", "Theme : analyse des reseaux", "Encadre par Dr MARTIN", "Soutenu en 2024"]
    ):
        dessin.text((150, 300 + 140 * i), ligne, fill=0, font=police)
    image.save(tmp_path / "page.png")
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_image(page.rect, filename=str(tmp_path / "page.png"))
    (tmp_path / "corpus").mkdir()
    doc.save(tmp_path / "corpus" / "scan.pdf")
    (tmp_path / "corpus" / "test.pdf").write_bytes(b"jamais ouvert")
    manifeste = [
        {"doc_id": "MNM-000001", "chemin": "scan.pdf", "label": "memoire", "split": "train"},
        {"doc_id": "MNM-000002", "chemin": "test.pdf", "label": "memoire", "split": "test"},
    ]
    (tmp_path / "m.json").write_text(json.dumps(manifeste), encoding="utf-8")
    resultat = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--corpus",
            str(tmp_path / "corpus"),
            "--manifest",
            str(tmp_path / "m.json"),
            "--out",
            str(tmp_path / "r"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert resultat.returncode == 0, resultat.stderr
    with open(tmp_path / "r" / "scans_ocr.csv", newline="", encoding="utf-8") as flux:
        lignes = list(csv.DictReader(flux))
    assert [r["doc_id"] for r in lignes] == ["MNM-000001"], "le test scellé est ignoré"
    assert lignes[0]["exploitable"] == "OUI" and lignes[0]["coherence_label"] == "OK"
