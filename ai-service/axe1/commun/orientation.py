"""Orientation d'une page scannée ou photographiée : détection par Tesseract (OSD) et rotation.

Une page tournée de 90, 180 ou 270 degrés rend l'OCR et la détection des zones
inopérants. Tesseract estime l'orientation du texte (mode ``--psm 0``, modèle
``osd``) et renvoie l'angle de rotation qui remet la page à l'endroit, avec une
confiance. La page n'est tournée que si la confiance atteint un seuil : une
estimation faible laisse la page telle quelle plutôt que de la retourner à tort.

La détection d'orientation est désactivée dans la version figée v0.5.0
(``extraction.orientation.active`` dans ``configs/axe1.yaml``) ; son activation
suit la règle de décision écrite dans ``docs/regles_decision.md`` (section 10).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import pytesseract
from PIL import Image

from commun.tesseract import DELAI_SECONDES, fils_limites

ANGLES_VALIDES = (0, 90, 180, 270)
_RE_ROTATION = re.compile(r"Rotate:\s*(\d+)")
_RE_CONFIANCE = re.compile(r"Orientation confidence:\s*([0-9.]+)")


@dataclass(frozen=True)
class Orientation:
    """``rotation`` : angle (degrés, sens horaire) à appliquer pour remettre la page à l'endroit."""

    rotation: int
    confiance: float


def lire_sortie_osd(sortie: str) -> Orientation:
    """Analyse la sortie texte de ``pytesseract.image_to_osd``."""
    rotation = _RE_ROTATION.search(sortie)
    confiance = _RE_CONFIANCE.search(sortie)
    if rotation is None or confiance is None:
        raise ValueError("sortie OSD sans angle ni confiance")
    angle = int(rotation.group(1)) % 360
    if angle not in ANGLES_VALIDES:
        raise ValueError(f"angle OSD inattendu : {angle}")
    return Orientation(angle, float(confiance.group(1)))


def estimer_orientation(image: Image.Image) -> Orientation | None:
    """Orientation estimée, ou None quand Tesseract ne trouve pas assez de texte pour conclure."""
    try:
        sortie = pytesseract.image_to_osd(
            image.convert("L"), config="--psm 0 -c min_characters_to_try=10", timeout=DELAI_SECONDES
        )
    except (pytesseract.TesseractError, RuntimeError):  # RuntimeError : délai dépassé (timeout de pytesseract)
        return None
    return lire_sortie_osd(sortie)


def tourner(image: Image.Image, rotation: int) -> Image.Image:
    """Applique la rotation horaire indiquée par l'OSD ; PIL tourne dans le sens trigonométrique."""
    if rotation % 360 == 0:
        return image
    return image.rotate(-rotation, expand=True)


def lisibilite(image: Image.Image) -> float:
    """Somme des confiances de Tesseract sur les mots d'au moins trois lettres : élevée quand la page est à l'endroit."""
    with fils_limites():
        donnees = pytesseract.image_to_data(
            image.convert("L"), lang="fra", output_type=pytesseract.Output.DICT, timeout=DELAI_SECONDES
        )
    mots = zip(donnees["text"], donnees["conf"], strict=True)
    return sum(float(confiance) for mot, confiance in mots if len(re.findall(r"[^\W\d_]", str(mot))) >= 3 and float(confiance) > 0)


def remettre_a_l_endroit(image: Image.Image, confiance_min: float, verifier: bool = False) -> tuple[Image.Image, int]:
    """Page remise à l'endroit et rotation appliquée (0 si l'estimation est absente ou trop peu sûre).

    ``verifier`` (v1.2.0, D23) : la rotation proposée n'est gardée que si la page tournée se lit mieux que la page
    d'origine. L'OSD retournait à tort des couvertures droites, avec une confiance de 1 à 2."""
    orientation = estimer_orientation(image)
    if orientation is None or orientation.confiance < confiance_min or orientation.rotation == 0:
        return image, 0
    tournee = tourner(image, orientation.rotation)
    if verifier and lisibilite(tournee) <= lisibilite(image):
        return image, 0
    return tournee, orientation.rotation
