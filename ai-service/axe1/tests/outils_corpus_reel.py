"""Fabrique de petits documents factices pour les tests du corpus réel (aucune donnée réelle)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image

TEXTE = (
    "Université de Démonstration MNEMIA. Mémoire de Master. Étude des ondes acoustiques par modèles de transport. "
    "Présenté par DUPONT Alpha. Sous la direction de Dr MARTIN Bêta. Année académique 2024-2025. "
)


def pdf_texte(chemin: Path, pages: int = 3, graine: int = 0, titre: str = "", texte: str = TEXTE) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for i in range(pages):
        page = doc.new_page(width=595, height=842)
        page.insert_textbox(pymupdf.Rect(50, 50, 545, 800), f"{titre} Page {i + 1}. " + texte * 6 + f" Variante {graine}.", fontsize=10)
    doc.set_metadata({"producer": f"test-{graine}"})
    doc.save(chemin)
    doc.close()
    return chemin


def image_page(largeur: int = 1240, hauteur: int = 1754, graine: int = 0, flou: bool = False) -> Image.Image:
    generateur = np.random.default_rng(graine)
    pixels = np.full((hauteur, largeur), 235, dtype=np.uint8)
    for _ in range(40):
        y = int(generateur.integers(50, hauteur - 60))
        x = int(generateur.integers(50, largeur // 2))
        pixels[y : y + 12, x : x + int(generateur.integers(100, largeur // 2))] = 20
    image = Image.fromarray(pixels)
    return image.resize((largeur // 8, hauteur // 8)).resize((largeur, hauteur)) if flou else image


def pdf_scan(chemin: Path, pages: int = 2, dpi: int = 200, graine: int = 0, texte_cache: str = "") -> Path:
    """PDF dont chaque page est une image pleine page à la résolution ``dpi``."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    largeur, hauteur = round(8.27 * dpi), round(11.69 * dpi)
    for i in range(pages):
        page = doc.new_page(width=595, height=842)
        image = image_page(largeur, hauteur, graine + i)
        tampon = Path(chemin.parent / f".tmp_{chemin.stem}_{i}.png")
        image.save(tampon)
        page.insert_image(page.rect, filename=str(tampon))
        tampon.unlink()
        if texte_cache:
            page.insert_text((60, 60), texte_cache, fontsize=8)
    doc.save(chemin)
    doc.close()
    return chemin
