import numpy as np

from sous_axe_1_4_extraction.ocr_archivage.metriques import erreur_caracteres
from sous_axe_1_4_extraction.ocr_archivage.moteur_ocr import lire_page, lire_zone, version_moteur

from .conftest import LIGNES_SYNTHETIQUES


def test_version_du_moteur_renseignee() -> None:
    assert version_moteur()


def test_lecture_page_propre(page_synthetique, configuration) -> None:
    gris = np.asarray(page_synthetique.convert("L"))
    resultat = lire_page(gris, configuration)
    reference = "\n".join(LIGNES_SYNTHETIQUES)
    assert erreur_caracteres(reference, resultat.texte).taux < 0.15
    assert resultat.duree_secondes > 0
    assert 0 <= resultat.confiance_moyenne <= 100


def test_lecture_zone_limitee_a_la_boite(page_synthetique, configuration) -> None:
    gris = np.asarray(page_synthetique.convert("L"))
    resultat = lire_zone(gris, (60, 60, 1100, 90), configuration)
    assert erreur_caracteres(LIGNES_SYNTHETIQUES[0], resultat.texte).taux < 0.15
