import numpy as np
from PIL import Image

from sous_axe_1_4_extraction.ocr_archivage.metriques import erreur_caracteres
from sous_axe_1_4_extraction.ocr_archivage.moteur_ocr import lire_page
from sous_axe_1_4_extraction.ocr_archivage.pretraitement import (
    doit_inverser,
    estimer_inclinaison,
    pretraiter_page,
    redresser,
)

from .conftest import LIGNES_SYNTHETIQUES, dessiner_page

REFERENCE = "\n".join(LIGNES_SYNTHETIQUES)


def _gris(image: Image.Image) -> np.ndarray:
    return np.asarray(image.convert("L"))


def test_polarite_texte_sombre_sur_fond_clair(page_synthetique) -> None:
    assert not doit_inverser(_gris(page_synthetique))


def test_polarite_texte_clair_sur_fond_bleu() -> None:
    page = dessiner_page(couleur_fond=(10, 40, 140), couleur_texte=(255, 255, 255))
    assert doit_inverser(_gris(page))


def test_inclinaison_estimee_proche_de_l_angle_applique(page_synthetique, configuration) -> None:
    inclinee = page_synthetique.rotate(3, expand=False, fillcolor=(255, 255, 255))
    angle = estimer_inclinaison(_gris(inclinee), configuration)
    assert abs(abs(angle) - 3.0) <= 1.0


def test_redressement_annule_l_inclinaison(page_synthetique, configuration) -> None:
    inclinee = _gris(page_synthetique.rotate(4, expand=False, fillcolor=(255, 255, 255)))
    angle = estimer_inclinaison(inclinee, configuration)
    residuel = estimer_inclinaison(redresser(inclinee, angle), configuration)
    assert abs(residuel) <= configuration.pas_inclinaison_degres


def test_page_tournee_d_un_quart_de_tour_redevient_lisible(page_synthetique, configuration) -> None:
    tournee = page_synthetique.rotate(90, expand=True)
    preparation = pretraiter_page(tournee, configuration)
    assert preparation.rotation_degres in (90, 270)
    texte = lire_page(preparation.image, configuration).texte
    assert erreur_caracteres(REFERENCE, texte).taux < 0.25


def test_texte_blanc_sur_fond_bleu_redevient_lisible(configuration) -> None:
    page = dessiner_page(couleur_fond=(10, 40, 140), couleur_texte=(255, 255, 255))
    preparation = pretraiter_page(page, configuration)
    assert preparation.polarite_inversee
    texte = lire_page(preparation.image, configuration).texte
    assert erreur_caracteres(REFERENCE, texte).taux < 0.25
