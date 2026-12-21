"""Fixtures communes : configuration et pages synthétiques (aucune donnée du corpus)."""
from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

from sous_axe_1_4_extraction.ocr_archivage.configuration import Configuration, charger_configuration

RACINE = Path(__file__).resolve().parents[2]  # ai-service/axe1

LIGNES_SYNTHETIQUES = [
    "UNIVERSITE DE DOUALA",
    "Ecole Nationale Superieure Polytechnique",
    "Memoire de fin d'etudes",
    "Annee academique 2025 2026",
]


@pytest.fixture(scope="session")
def configuration() -> Configuration:
    return charger_configuration(RACINE / "configs" / "ocr_archivage.yaml")


def dessiner_page(
    couleur_fond: tuple[int, int, int] = (255, 255, 255),
    couleur_texte: tuple[int, int, int] = (0, 0, 0),
) -> Image.Image:
    page = Image.new("RGB", (1240, 1000), couleur_fond)
    crayon = ImageDraw.Draw(page)
    police = ImageFont.load_default(size=48)
    for rang, ligne in enumerate(LIGNES_SYNTHETIQUES):
        crayon.text((80, 80 + rang * 120), ligne, fill=couleur_texte, font=police)
    return page


@pytest.fixture()
def page_synthetique() -> Image.Image:
    return dessiner_page()
