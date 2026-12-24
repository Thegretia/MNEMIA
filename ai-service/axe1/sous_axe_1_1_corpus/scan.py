"""Simulation de numérisation et rendu des pages en images.

Un PDF « scan » est construit en rendant le PDF numérique, en dégradant
chaque page (rotation, flou, bruit, contraste, compression JPEG, ombre) puis
en l'enregistrant comme PDF image sans couche texte. Les boîtes de la
couverture subissent la même rotation.
"""

from __future__ import annotations

import io
import math
import random
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageEnhance, ImageFilter


@dataclass(frozen=True)
class ParametresDegradation:
    angle_deg: float
    flou: float
    bruit: float
    contraste: float
    luminosite: float
    qualite_jpeg: int
    ombre: float

    @staticmethod
    def tirer(generateur: random.Random) -> ParametresDegradation:
        return ParametresDegradation(
            angle_deg=generateur.uniform(-2.0, 2.0),
            flou=generateur.uniform(0.0, 1.3),
            bruit=generateur.uniform(2.0, 14.0),
            contraste=generateur.uniform(0.65, 1.05),
            luminosite=generateur.uniform(0.9, 1.1),
            qualite_jpeg=generateur.randint(35, 85),
            ombre=generateur.uniform(0.0, 0.25),
        )


def rendre_pages(chemin_pdf: Path, dpi: int, nombre: int | None = None) -> list[Image.Image]:
    """Rend en niveaux de gris les ``nombre`` premières pages d'un PDF, ou toutes si ``nombre`` vaut None.

    Un vrai mémoire compte souvent plus de cent pages alors que la chaîne n'en
    lit que deux : tout rendre coûterait du temps et de la mémoire pour rien.
    """
    document = pdfium.PdfDocument(str(chemin_pdf))
    try:
        limite = len(document) if nombre is None else min(nombre, len(document))
        return [document[i].render(scale=dpi / 72).to_pil().convert("L") for i in range(limite)]
    finally:
        document.close()


def rendre_page(chemin_pdf: Path, dpi: int, rang: int) -> Image.Image:
    """Rend une seule page (rang compté à partir de 0) en niveaux de gris."""
    document = pdfium.PdfDocument(str(chemin_pdf))
    try:
        return document[rang].render(scale=dpi / 72).to_pil().convert("L")
    finally:
        document.close()


# Grand côté d'une page A4, en points PDF.
GRAND_COTE_A4_PT = 842.0


def facteur_a4(chemin_pdf: Path) -> float:
    """Facteur de résolution (au plus 1) qui ramène la page 1 à la taille d'une page A4.

    Certaines photos sont déposées avec une page PDF trois à quatre fois plus grande que l'A4."""
    document = pdfium.PdfDocument(str(chemin_pdf))
    try:
        return min(1.0, GRAND_COTE_A4_PT / max(document[0].get_size()))
    finally:
        document.close()


def compter_pages(chemin_pdf: Path) -> int:
    document = pdfium.PdfDocument(str(chemin_pdf))
    try:
        return len(document)
    finally:
        document.close()


def degrader(image: Image.Image, p: ParametresDegradation, graine: int) -> Image.Image:
    generateur = np.random.default_rng(graine)
    sortie = image.rotate(p.angle_deg, resample=Image.Resampling.BILINEAR, fillcolor=255)
    if p.flou > 0.05:
        sortie = sortie.filter(ImageFilter.GaussianBlur(p.flou))
    sortie = ImageEnhance.Contrast(sortie).enhance(p.contraste)
    sortie = ImageEnhance.Brightness(sortie).enhance(p.luminosite)
    tableau = np.asarray(sortie, dtype=np.float32)
    if p.ombre > 0:
        largeur = tableau.shape[1]
        degrade = np.linspace(1.0 - p.ombre, 1.0, largeur, dtype=np.float32)
        if generateur.random() < 0.5:
            degrade = degrade[::-1]
        tableau = tableau * degrade[None, :]
    tableau = tableau + generateur.normal(0.0, p.bruit, tableau.shape).astype(np.float32)
    sortie = Image.fromarray(np.clip(tableau, 0, 255).astype(np.uint8), mode="L")
    tampon = io.BytesIO()
    sortie.save(tampon, format="JPEG", quality=p.qualite_jpeg)
    tampon.seek(0)
    return Image.open(tampon).convert("L")


def tourner_boite(boite: list[float], angle_deg: float, largeur: int, hauteur: int) -> list[float]:
    """Boîte englobante d'une boîte après rotation autour du centre (sens de PIL, anti-horaire)."""
    cx, cy = largeur / 2, hauteur / 2
    theta = math.radians(angle_deg)
    cos, sin = math.cos(theta), math.sin(theta)
    coins = [(boite[0], boite[1]), (boite[2], boite[1]), (boite[0], boite[3]), (boite[2], boite[3])]
    xs, ys = [], []
    for x, y in coins:
        dx, dy = x - cx, y - cy
        # Axe vertical vers le bas : une rotation anti-horaire à l'écran inverse le signe de sin.
        xs.append(cx + dx * cos + dy * sin)
        ys.append(cy - dx * sin + dy * cos)
    return [max(0.0, min(xs)), max(0.0, min(ys)), min(float(largeur), max(xs)), min(float(hauteur), max(ys))]


DATE_FIGEE = time.strptime("2026-12-16", "%Y-%m-%d")


def construire_pdf_scan(
    chemin_numerique: Path,
    chemin_scan: Path,
    dpi: int,
    parametres: ParametresDegradation,
    graine: int,
) -> list[Image.Image]:
    """Écrit un PDF image dégradé à partir du PDF numérique et renvoie les pages dégradées."""
    pages = [degrader(p, parametres, graine + i) for i, p in enumerate(rendre_pages(chemin_numerique, dpi))]
    chemin_scan.parent.mkdir(parents=True, exist_ok=True)
    # Dates figées : sans elles, Pillow écrit l'heure courante dans le PDF et deux générations
    # du même corpus n'ont pas la même empreinte (constaté le 18/12 : même sélection, autre SHA-256).
    pages[0].save(
        chemin_scan,
        format="PDF",
        save_all=True,
        append_images=pages[1:],
        resolution=float(dpi),
        creationDate=DATE_FIGEE,
        modDate=DATE_FIGEE,
    )
    return pages
