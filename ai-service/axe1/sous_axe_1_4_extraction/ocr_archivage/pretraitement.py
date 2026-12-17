"""Préparation d'une page avant lecture : polarité, orientation, inclinaison.

Le filigrane et la perspective ne sont pas traités ici : ils seront ajoutés
après observation de pages réelles, avec une mesure de leur effet sur l'erreur.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import pypdfium2
import pytesseract
from PIL import Image, ImageOps

from .configuration import Configuration

EXTENSIONS_IMAGE = {".jpg", ".jpeg", ".png"}


@dataclass(frozen=True)
class ResultatPretraitement:
    image: np.ndarray
    rotation_degres: int
    inclinaison_degres: float
    polarite_inversee: bool
    confiance_orientation: float


def charger_page(chemin: Path, numero_page: int, dpi: int) -> Image.Image:
    """Charge une page (indice depuis 0) d'un PDF ou une image, en RVB.

    Le rendu applique l'indicateur de rotation du PDF ; l'orientation EXIF des
    photos est appliquée pour que toutes les sources suivent la même règle.
    """
    if chemin.suffix.lower() == ".pdf":
        document = pypdfium2.PdfDocument(str(chemin))
        try:
            page = document[numero_page]
            return page.render(scale=dpi / 72.0).to_pil().convert("RGB")
        finally:
            document.close()
    if chemin.suffix.lower() in EXTENSIONS_IMAGE:
        with Image.open(chemin) as image:
            return ImageOps.exif_transpose(image).convert("RGB")
    raise ValueError(f"Format non pris en charge : {chemin.suffix}")


def _vers_gris(image: Image.Image) -> np.ndarray:
    return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2GRAY)


def doit_inverser(gris: np.ndarray) -> bool:
    """Vrai si la majorité des pixels est sombre, donc si le texte est probablement clair."""
    seuil, _ = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return float(np.mean(gris < seuil)) > 0.5


def corriger_orientation(
    gris: np.ndarray, confiance_minimale: float
) -> tuple[np.ndarray, int, float]:
    """Applique la rotation par quarts de tour détectée par le module d'orientation de Tesseract."""
    try:
        resultat = pytesseract.image_to_osd(
            gris, config="--psm 0", output_type=pytesseract.Output.DICT
        )
    except pytesseract.TesseractError:
        return gris, 0, 0.0
    angle = int(resultat["rotate"])
    confiance = float(resultat["orientation_conf"])
    if angle == 0 or confiance < confiance_minimale:
        return gris, 0, confiance
    rotations = {
        90: cv2.ROTATE_90_CLOCKWISE,
        180: cv2.ROTATE_180,
        270: cv2.ROTATE_90_COUNTERCLOCKWISE,
    }
    return cv2.rotate(gris, rotations[angle]), angle, confiance


def _matrice_rotation(gris: np.ndarray, angle: float) -> np.ndarray:
    hauteur, largeur = gris.shape[:2]
    return cv2.getRotationMatrix2D((largeur / 2.0, hauteur / 2.0), angle, 1.0)


def estimer_inclinaison(gris: np.ndarray, configuration: Configuration) -> float:
    """Angle (degrés, sens de OpenCV) qui rend les lignes de texte les plus horizontales.

    Critère : variance des sommes par ligne du texte binarisé, maximale quand
    les lignes sont alignées avec les lignes de pixels.
    """
    facteur = configuration.largeur_estimation_pixels / gris.shape[1]
    reduite = cv2.resize(gris, None, fx=facteur, fy=facteur, interpolation=cv2.INTER_AREA)
    _, binaire = cv2.threshold(reduite, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    maximum = configuration.inclinaison_maximale_degres
    pas = configuration.pas_inclinaison_degres
    meilleur_angle, meilleur_score = 0.0, -1.0
    for angle in np.arange(-maximum, maximum + pas, pas):
        matrice = _matrice_rotation(binaire, float(angle))
        tournee = cv2.warpAffine(binaire, matrice, binaire.shape[::-1])
        score = float(np.var(tournee.sum(axis=1, dtype=np.float64)))
        if score > meilleur_score:
            meilleur_angle, meilleur_score = float(angle), score
    return meilleur_angle


def redresser(gris: np.ndarray, angle: float) -> np.ndarray:
    if abs(angle) < 1e-6:
        return gris
    matrice = _matrice_rotation(gris, angle)
    return cv2.warpAffine(
        gris,
        matrice,
        gris.shape[::-1],
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def pretraiter_page(image: Image.Image, configuration: Configuration) -> ResultatPretraitement:
    """Polarité, orientation par quarts de tour, puis inclinaison fine."""
    gris = _vers_gris(image)
    inversee = doit_inverser(gris)
    if inversee:
        gris = cv2.bitwise_not(gris)
    gris, rotation, confiance = corriger_orientation(
        gris, configuration.confiance_orientation_minimale
    )
    angle = estimer_inclinaison(gris, configuration)
    gris = redresser(gris, angle)
    return ResultatPretraitement(gris, rotation, angle, inversee, confiance)
