"""Qualité d'un recadrage avant OCR (tâche J4 de NOUMEDEM MEGNIKENG Nerge).

Un crop vide ou presque noir donne à l'OCR un texte vide ou inventé. ``qualite`` mesure la part d'encre après
binarisation d'Otsu et classe le crop : ``ok``, ``trop_petit``, ``quasi_vide`` (moins de 0,5 % d'encre) ou
``trop_noir`` (plus de 60 %). Une page inversée (texte clair sur bandeau sombre, fréquent sur les vraies
couvertures) est ramenée à du texte sombre par ``texte_sombre`` avant l'OCR.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

COTE_MIN = 12
ENCRE_MIN = 0.005
ENCRE_MAX = 0.6
# Au-dessus de cette part de pixels sombres après Otsu, le fond est sombre et le texte clair.
FOND_SOMBRE = 0.5


@dataclass(frozen=True)
class QualiteCrop:
    statut: str
    encre: float


def part_sombre(gris: np.ndarray) -> float:
    """Part de pixels sous le seuil d'Otsu ; 0 pour une image unie claire, 1 pour une image unie sombre."""
    if int(gris.max()) - int(gris.min()) < 10:
        return 0.0 if float(gris.mean()) > 127 else 1.0
    seuil, _ = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return float((gris <= seuil).mean())


def texte_sombre(gris: np.ndarray) -> np.ndarray:
    """Inverse un crop à fond sombre et texte clair ; renvoie l'image inchangée sinon."""
    if min(gris.shape) >= COTE_MIN and FOND_SOMBRE < part_sombre(gris) < 1.0:
        return np.asarray(255 - gris, dtype=np.uint8)
    return gris


def qualite(gris: np.ndarray) -> QualiteCrop:
    if min(gris.shape) < COTE_MIN:
        return QualiteCrop("trop_petit", 0.0)
    encre = part_sombre(gris)
    if encre < ENCRE_MIN:
        return QualiteCrop("quasi_vide", encre)
    if encre > ENCRE_MAX:
        return QualiteCrop("trop_noir", encre)
    return QualiteCrop("ok", encre)
