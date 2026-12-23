"""Moteurs OCR derrière une interface commune : Tesseract (pytesseract) et EasyOCR.

Les deux moteurs renvoient des lignes avec leur boîte (pixels de l'image
fournie) et une confiance dans [0, 1], ce qui permet de les comparer sur les
mêmes entrées.
"""

from __future__ import annotations

import copy
import hashlib
import itertools
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Protocol

import numpy as np
import pytesseract

from commun.tesseract import DELAI_SECONDES, fils_limites

# Conservé sous son ancien nom : le code est maintenant dans commun/tesseract.py (verrou et compteur, MED-18).
fils_tesseract_limites = fils_limites


@dataclass
class LigneOCR:
    texte: str
    boite: list[float]
    confiance: float


@dataclass
class ResultatOCR:
    lignes: list[LigneOCR] = field(default_factory=list)

    @property
    def texte(self) -> str:
        return "\n".join(ligne.texte for ligne in self.lignes)

    @property
    def confiance_moyenne(self) -> float:
        if not self.lignes:
            return 0.0
        return float(np.mean([ligne.confiance for ligne in self.lignes]))


class MoteurOCR(Protocol):
    nom: str

    def reconnaitre(self, image: np.ndarray) -> ResultatOCR: ...


class MoteurTesseract:
    """Tesseract LSTM (--oem 1) ; ``psm`` 6 suppose un bloc de texte uniforme."""

    nom = "tesseract"

    #: Résultats gardés pour ne pas relire la même image à chaque passe du pipeline (page 1 lue 4 fois ou plus).
    TAILLE_CACHE = 8

    def __init__(self, langue: str = "fra", psm: int = 6) -> None:
        self.langue = langue
        self.psm = psm
        self._cache: dict[str, ResultatOCR] = {}

    def reconnaitre(self, image: np.ndarray) -> ResultatOCR:
        empreinte = hashlib.sha256(np.ascontiguousarray(image).tobytes()).hexdigest() + f":{image.shape}:{image.dtype}"
        if empreinte in self._cache:
            return copy.deepcopy(self._cache[empreinte])  # copie : l'appelant peut modifier le résultat
        resultat = self._lire(image)
        if len(self._cache) >= self.TAILLE_CACHE:
            self._cache.pop(next(iter(self._cache)))
        self._cache[empreinte] = copy.deepcopy(resultat)
        return resultat

    def _lire(self, image: np.ndarray) -> ResultatOCR:
        with fils_limites():
            donnees: dict[str, list[Any]] = pytesseract.image_to_data(
                image, lang=self.langue, config=f"--oem 1 --psm {self.psm}", output_type=pytesseract.Output.DICT,
                timeout=DELAI_SECONDES,
            )
        par_ligne: dict[tuple[int, int, int], list[int]] = {}
        for i, mot in enumerate(donnees["text"]):
            if str(mot).strip() and float(donnees["conf"][i]) >= 0:
                cle = (donnees["block_num"][i], donnees["par_num"][i], donnees["line_num"][i])
                par_ligne.setdefault(cle, []).append(i)
        resultat = ResultatOCR()
        for indices in _couper_colonnes(par_ligne.values(), donnees):
            x0 = min(donnees["left"][i] for i in indices)
            y0 = min(donnees["top"][i] for i in indices)
            x1 = max(donnees["left"][i] + donnees["width"][i] for i in indices)
            y1 = max(donnees["top"][i] + donnees["height"][i] for i in indices)
            texte = " ".join(str(donnees["text"][i]).strip() for i in indices)
            confiance = float(np.mean([float(donnees["conf"][i]) for i in indices])) / 100
            resultat.lignes.append(LigneOCR(texte, [x0, y0, x1, y1], confiance))
        return resultat


def _couper_colonnes(lignes: Any, donnees: dict[str, list[Any]]) -> list[list[int]]:
    """Coupe une ligne Tesseract quand l'écart entre deux mots dépasse trois hauteurs de mot.

    Tesseract peut fusionner deux colonnes alignées verticalement en une seule ligne.
    """
    segments: list[list[int]] = []
    for indices in lignes:
        ordre = sorted(indices, key=lambda i: donnees["left"][i])
        hauteur = float(np.median([donnees["height"][i] for i in ordre]))
        segments.append([ordre[0]])
        for precedent, courant in itertools.pairwise(ordre):
            ecart = donnees["left"][courant] - (donnees["left"][precedent] + donnees["width"][precedent])
            if ecart > 3 * hauteur:
                segments.append([courant])
            else:
                segments[-1].append(courant)
    return segments


@lru_cache(maxsize=2)
def _lecteur_easyocr(langues: tuple[str, ...]) -> Any:
    import easyocr

    return easyocr.Reader(list(langues), gpu=False, verbose=False)


class MoteurEasyOCR:
    """EasyOCR (détecteur CRAFT et reconnaissance CRNN) sur CPU ; lignes regroupées par EasyOCR (paragraph=False)."""

    nom = "easyocr"

    def __init__(self, langues: tuple[str, ...] = ("fr",)) -> None:
        self.langues = langues

    def reconnaitre(self, image: np.ndarray) -> ResultatOCR:
        lecteur = _lecteur_easyocr(self.langues)
        brut = lecteur.readtext(image, detail=1, paragraph=False)
        elements = []
        for coins, texte, confiance in brut:
            xs = [p[0] for p in coins]
            ys = [p[1] for p in coins]
            elements.append(LigneOCR(str(texte), [min(xs), min(ys), max(xs), max(ys)], float(confiance)))
        return ResultatOCR(fusionner_en_lignes(elements))


def fusionner_en_lignes(elements: list[LigneOCR]) -> list[LigneOCR]:
    """Regroupe des fragments dont les centres verticaux sont proches, puis les ordonne de gauche à droite."""
    elements = sorted(elements, key=lambda e: ((e.boite[1] + e.boite[3]) / 2, e.boite[0]))
    lignes: list[list[LigneOCR]] = []
    for e in elements:
        centre = (e.boite[1] + e.boite[3]) / 2
        hauteur = e.boite[3] - e.boite[1]
        if lignes:
            derniere = lignes[-1]
            centre_ref = np.mean([(x.boite[1] + x.boite[3]) / 2 for x in derniere])
            if abs(centre - centre_ref) < 0.5 * hauteur:
                derniere.append(e)
                continue
        lignes.append([e])
    fusion = []
    for groupe in lignes:
        groupe.sort(key=lambda e: e.boite[0])
        fusion.append(
            LigneOCR(
                " ".join(e.texte for e in groupe),
                [
                    min(e.boite[0] for e in groupe),
                    min(e.boite[1] for e in groupe),
                    max(e.boite[2] for e in groupe),
                    max(e.boite[3] for e in groupe),
                ],
                float(np.mean([e.confiance for e in groupe])),
            )
        )
    return fusion


def creer_moteur(nom: str, langue_tesseract: str = "fra", psm: int = 6, langues_easyocr: tuple[str, ...] = ("fr",)) -> MoteurOCR:
    if nom == "tesseract":
        return MoteurTesseract(langue_tesseract, psm)
    if nom == "easyocr":
        return MoteurEasyOCR(langues_easyocr)
    raise ValueError(f"moteur OCR inconnu : {nom}")
