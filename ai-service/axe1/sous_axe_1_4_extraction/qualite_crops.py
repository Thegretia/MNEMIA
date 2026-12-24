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


# Une gouttière sépare deux colonnes : bande presque sans encre, hors des bords de la zone.
BORDS_GOUTTIERE = (0.2, 0.85)
ENCRE_GOUTTIERE = 0.004


def couper_en_colonnes(gris: np.ndarray, gouttiere_min: float) -> list[np.ndarray]:
    """Coupe une zone d'encadrants à sa plus large gouttière verticale ; renvoie la zone entière s'il n'y en a pas.

    ``gris`` : zone au fond déjà normalisé (texte sombre sur fond clair). ``gouttiere_min`` : largeur minimale en pixels ;
    elle dépend de la page et non de la zone, sinon l'espace entre un nom et son prénom passe pour une gouttière."""
    largeur = gris.shape[1]
    if min(gris.shape) < COTE_MIN or int(gris.max()) - int(gris.min()) < 10:
        return [gris]
    seuil, _ = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    vide = (gris <= seuil).mean(axis=0) < ENCRE_GOUTTIERE
    debut, meilleure = -1, (0, 0)
    for x in range(largeur + 1):
        if x < largeur and vide[x]:
            debut = x if debut < 0 else debut
        elif debut >= 0:
            milieu = (debut + x) / 2 / largeur
            if BORDS_GOUTTIERE[0] < milieu < BORDS_GOUTTIERE[1] and x - debut > meilleure[1] - meilleure[0]:
                meilleure = (debut, x)
            debut = -1
    if meilleure[1] - meilleure[0] < gouttiere_min:
        return [gris]
    coupe = (meilleure[0] + meilleure[1]) // 2
    return [np.ascontiguousarray(gris[:, :coupe]), np.ascontiguousarray(gris[:, coupe:])]
