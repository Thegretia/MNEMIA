import shutil

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from commun.pretraitement_image import VARIANTES, estimer_inclinaison, normaliser_fond
from sous_axe_1_4_extraction.ocr import LigneOCR, MoteurTesseract, fusionner_en_lignes


def _page_texte() -> np.ndarray:
    image = Image.new("L", (900, 500), 255)
    dessin = ImageDraw.Draw(image)
    police = ImageFont.load_default(size=28)
    for k in range(8):
        dessin.text((60, 40 + 55 * k), "Ligne de texte numero " + str(k), fill=0, font=police)
    return np.asarray(image)


def test_variantes_conservent_forme_et_type() -> None:
    page = _page_texte()
    for nom, fonction in VARIANTES.items():
        sortie = fonction(page)
        assert sortie.shape == page.shape, nom
        assert sortie.dtype == np.uint8, nom


def test_inclinaison_estimee_compense_la_rotation() -> None:
    page = Image.fromarray(_page_texte()).rotate(1.5, fillcolor=255)
    assert estimer_inclinaison(np.asarray(page)) == pytest.approx(-1.5, abs=0.3)


def test_normalisation_du_fond_supprime_un_degrade() -> None:
    page = _page_texte().astype(np.float32)
    degrade = np.linspace(0.55, 1.0, page.shape[1], dtype=np.float32)
    ombree = (page * degrade[None, :]).astype(np.uint8)
    corrigee = normaliser_fond(ombree)
    fond = corrigee[corrigee > 128]
    assert fond.std() < ombree[ombree > 100].std()


def test_fusion_des_fragments_en_lignes() -> None:
    fragments = [
        LigneOCR("monde", [60, 10, 100, 30], 0.8),
        LigneOCR("bonjour", [0, 12, 50, 30], 0.9),
        LigneOCR("suite", [0, 50, 40, 70], 0.7),
    ]
    lignes = fusionner_en_lignes(fragments)
    assert [ligne.texte for ligne in lignes] == ["bonjour monde", "suite"]


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract absent")
def test_tesseract_lit_une_page_propre() -> None:
    resultat = MoteurTesseract("fra", psm=6).reconnaitre(_page_texte())
    assert "texte" in resultat.texte
    assert 0 < resultat.confiance_moyenne <= 1
