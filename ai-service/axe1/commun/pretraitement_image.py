"""Variantes de prétraitement d'image avant OCR, comparées dans le sous-axe 1.4.

Chaque variante prend et renvoie une image en niveaux de gris (tableau uint8).
"""

from __future__ import annotations

from collections.abc import Callable

import cv2
import numpy as np

ANGLES_REDRESSEMENT = np.arange(-3.0, 3.01, 0.25)
# Écart-type du flou gaussien qui estime le fond, en pixels du rendu à la résolution du corpus.
SIGMA_FOND = 25.0


def estimer_inclinaison(gris: np.ndarray) -> float:
    """Angle (degrés) qui maximise la variance du profil de projection horizontal des pixels sombres."""
    reduite = cv2.resize(gris, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    _, binaire = cv2.threshold(reduite, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    hauteur, largeur = binaire.shape
    centre = (largeur / 2, hauteur / 2)
    meilleur_angle, meilleur_score = 0.0, -1.0
    for angle in ANGLES_REDRESSEMENT:
        matrice = cv2.getRotationMatrix2D(centre, float(angle), 1.0)
        tournee = cv2.warpAffine(binaire, matrice, (largeur, hauteur), flags=cv2.INTER_NEAREST)
        score = float(np.var(tournee.sum(axis=1)))
        if score > meilleur_score:
            meilleur_angle, meilleur_score = float(angle), score
    return meilleur_angle


def redresser(gris: np.ndarray) -> np.ndarray:
    angle = estimer_inclinaison(gris)
    if angle == 0.0:
        return gris
    hauteur, largeur = gris.shape
    matrice = cv2.getRotationMatrix2D((largeur / 2, hauteur / 2), angle, 1.0)
    return cv2.warpAffine(gris, matrice, (largeur, hauteur), flags=cv2.INTER_LINEAR, borderValue=255)


def otsu(gris: np.ndarray) -> np.ndarray:
    _, binaire = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return binaire


def median(gris: np.ndarray) -> np.ndarray:
    return cv2.medianBlur(gris, 3)


def normaliser_fond(gris: np.ndarray) -> np.ndarray:
    """Divise par le fond estimé (flou gaussien large) pour supprimer ombres et faible contraste."""
    fond = cv2.GaussianBlur(gris, (0, 0), SIGMA_FOND)
    return cv2.divide(gris, fond, scale=255)


def adaptatif(gris: np.ndarray) -> np.ndarray:
    return cv2.adaptiveThreshold(gris, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15)


VARIANTES: dict[str, Callable[[np.ndarray], np.ndarray]] = {
    "aucun": lambda g: g,
    "otsu": otsu,
    "fond": normaliser_fond,
    "median_otsu": lambda g: otsu(median(g)),
    "fond_otsu": lambda g: otsu(normaliser_fond(g)),
    "redressement_otsu": lambda g: otsu(redresser(g)),
    "redressement_fond_otsu": lambda g: otsu(normaliser_fond(redresser(g))),
    "redressement_median_otsu": lambda g: otsu(median(redresser(g))),
    "adaptatif": adaptatif,
}


def nettete_laplacien(gris: np.ndarray) -> float:
    """Variance du laplacien : faible pour une image floue."""
    return float(cv2.Laplacian(gris, cv2.CV_64F).var())
