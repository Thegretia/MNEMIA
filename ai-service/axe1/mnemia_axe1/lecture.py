"""Lecture de pages entières : texte pour l'index du chatbot, page de garde pour la recherche et la filière."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import numpy as np
import pdfplumber

from commun.delai import restant
from commun.orientation import remettre_a_l_endroit, tourner
from commun.pretraitement_image import VARIANTES
from integration_recette.pipeline import ModelesCharges, detecter_type
from mnemia_axe1.resultat import propre
from sous_axe_1_1_corpus.scan import facteur_a4, rendre_page
from sous_axe_1_4_extraction.extraire import CARACTERES_PAGE_NATIVE, ParametresExtraction
from sous_axe_1_4_extraction.ocr import MoteurTesseract

# Mise en page automatique : une page intérieure n'est pas un bloc uniforme, contrairement à une zone de couverture.
PSM_PAGE = 3
ANNEE = re.compile(r"(?<![0-9])20[0-9]{2}(?![0-9])")


def _ocr(image: Any, variante: str) -> tuple[str, float]:
    resultat = MoteurTesseract("fra", PSM_PAGE).reconnaitre(VARIANTES[variante](np.asarray(image)))
    return resultat.texte, resultat.confiance_moyenne


def lire_pages(chemin_pdf: Path, p: ParametresExtraction) -> list[dict[str, Any]]:
    """Une page qui porte assez de texte natif est lue sans OCR ; une page blanche rend un texte vide."""
    dpi = max(1, round(p.dpi_ocr * facteur_a4(chemin_pdf)))
    pages = []
    with pdfplumber.open(chemin_pdf) as pdf:
        for i, page in enumerate(pdf.pages):
            restant()
            natif = propre(page.extract_text() or "")
            page.close()  # libère les objets lus : un mémoire compte parfois plusieurs centaines de pages
            if len(natif) >= CARACTERES_PAGE_NATIVE or (natif and not page.images):
                pages.append({"page_number": i + 1, "text": natif, "source": "native_text", "confidence": 1.0})
                continue
            texte, confiance = _ocr(rendre_page(chemin_pdf, dpi, i), p.variante_pretraitement)
            lu = propre(texte)
            # L'OCR d'une page peu fournie peut être plus pauvre que son texte natif.
            meilleur = (natif, "native_text", 1.0) if len(natif) > len(lu) else (lu, "ocr", round(confiance, 4))
            pages.append({"page_number": i + 1, "text": meilleur[0], "source": meilleur[1], "confidence": meilleur[2]})
    return pages


def texte_couverture(chemin_pdf: Path, modeles: ModelesCharges, rotation: int | None = None) -> str:
    """Texte complet de la première page. ``rotation`` : déjà connue après un traitement, sinon estimée."""
    if detecter_type(chemin_pdf) == "numerique":
        with pdfplumber.open(chemin_pdf) as pdf:
            return propre(pdf.pages[0].extract_text() or "")
    p, orientation = modeles.extraction, modeles.orientation or {}
    image = rendre_page(chemin_pdf, max(1, round(p.dpi_ocr * facteur_a4(chemin_pdf))), 0)
    if rotation:
        image = tourner(image, rotation)
    elif rotation is None and orientation.get("active", False):
        image, _ = remettre_a_l_endroit(image, float(orientation["confiance_min"]), bool(orientation.get("verifier", False)))
    return propre(_ocr(image, p.variante_pretraitement)[0])


def annee_citee(texte: str) -> int | None:
    trouvee = ANNEE.search(texte)
    return int(trouvee.group()) if trouvee else None
