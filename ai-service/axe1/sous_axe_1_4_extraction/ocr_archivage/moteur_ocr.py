"""Lecture d'une page ou d'une zone avec Tesseract."""
from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
import pytesseract

from commun.tesseract import DELAI_SECONDES, fils_limites

from .configuration import Configuration


@dataclass(frozen=True)
class Mot:
    texte: str
    confiance: float
    gauche: int
    haut: int
    largeur: int
    hauteur: int


@dataclass(frozen=True)
class ResultatOcr:
    texte: str
    mots: tuple[Mot, ...]
    confiance_moyenne: float
    duree_secondes: float


def version_moteur() -> str:
    return str(pytesseract.get_tesseract_version())


def _lire(image: np.ndarray, langues: str, mode_segmentation: int) -> ResultatOcr:
    debut = time.perf_counter()
    with fils_limites():
        donnees = pytesseract.image_to_data(
            image,
            lang=langues,
            config=f"--psm {mode_segmentation}",
            output_type=pytesseract.Output.DICT,
            timeout=DELAI_SECONDES,
        )
    duree = time.perf_counter() - debut

    mots: list[Mot] = []
    lignes: dict[tuple[int, int, int], list[str]] = {}
    for i, texte in enumerate(donnees["text"]):
        confiance = float(donnees["conf"][i])
        if confiance < 0 or not texte.strip():
            continue
        mots.append(
            Mot(
                texte.strip(),
                confiance,
                int(donnees["left"][i]),
                int(donnees["top"][i]),
                int(donnees["width"][i]),
                int(donnees["height"][i]),
            )
        )
        cle = (donnees["block_num"][i], donnees["par_num"][i], donnees["line_num"][i])
        lignes.setdefault(cle, []).append(texte.strip())

    texte_page = "\n".join(" ".join(mots_ligne) for mots_ligne in lignes.values())
    moyenne = float(np.mean([m.confiance for m in mots])) if mots else 0.0
    return ResultatOcr(texte_page, tuple(mots), moyenne, duree)


def lire_page(image: np.ndarray, configuration: Configuration) -> ResultatOcr:
    return _lire(image, configuration.langues, configuration.mode_segmentation_page)


def lire_zone(
    image: np.ndarray, boite_pixels: tuple[int, int, int, int], configuration: Configuration
) -> ResultatOcr:
    """Lit une zone donnée par (gauche, haut, largeur, hauteur), avec une marge de sécurité."""
    gauche, haut, largeur, hauteur = boite_pixels
    marge = configuration.marge_zone_pixels
    x0, y0 = max(gauche - marge, 0), max(haut - marge, 0)
    x1 = min(gauche + largeur + marge, image.shape[1])
    y1 = min(haut + hauteur + marge, image.shape[0])
    return _lire(
        image[y0:y1, x0:x1], configuration.langues, configuration.mode_segmentation_zone
    )
