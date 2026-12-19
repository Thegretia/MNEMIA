"""Tests du recadrage par zone et de l'OCR par crop (sous-axe 1.4), règle RG06.

Un champ non trouvé reste vide : le système ne l'invente jamais.

Les tests de logique injectent un faux moteur OCR et remplacent le rendu du PDF par une page grise
de taille connue : ils tournent sans Tesseract et sans PDF. Le test réel avec Tesseract est ignoré
si Tesseract est absent ; la CI l'exécute.

Note : extraire.py importe `resource`, module absent de Windows. Si ce module manque, on en pose un
vide pour pouvoir importer extraire.py ; sous Linux, le vrai module est utilisé.
"""

from __future__ import annotations

import shutil
import sys
import types
from pathlib import Path

import numpy as np
import pytest

try:
    import resource  # noqa: F401
except ImportError:  # Windows
    sys.modules["resource"] = types.ModuleType("resource")

from sous_axe_1_4_extraction import extraire
from sous_axe_1_4_extraction.extraire import ParametresExtraction, _champs_vides, extraire_ocr
from sous_axe_1_4_extraction.ocr import LigneOCR, MoteurTesseract, ResultatOCR

HAUTEUR, LARGEUR = 200, 300
PARAMETRES = ParametresExtraction(dpi_rendu=200, dpi_ocr=200, marge_crop=0.0, variante_pretraitement="aucun")
PDF_FACTICE = Path("document_factice.pdf")


class FauxMoteur:
    """Moteur OCR de test : note la taille de chaque image reçue et renvoie des réponses prévues."""

    nom = "faux"

    def __init__(self, *reponses: ResultatOCR) -> None:
        self.reponses = list(reponses)
        self.formes: list[tuple[int, ...]] = []

    def reconnaitre(self, image: np.ndarray) -> ResultatOCR:
        self.formes.append(image.shape)
        return self.reponses.pop(0) if self.reponses else ResultatOCR()


def lire(*lignes: str, confiance: float = 0.9) -> ResultatOCR:
    return ResultatOCR(lignes=[LigneOCR(texte=t, boite=[0.0, 0.0, 1.0, 1.0], confiance=confiance) for t in lignes])


def zone(classe: str, x0: int, y0: int, x1: int, y1: int) -> dict:
    return {"classe": classe, "x0": x0, "y0": y0, "x1": x1, "y1": y1}


@pytest.fixture
def page(monkeypatch: pytest.MonkeyPatch):
    """Remplace le rendu du PDF par `pages` pages blanches de HAUTEUR x LARGEUR pixels."""

    def installer(pages: int = 1) -> None:
        monkeypatch.setattr(
            extraire,
            "rendre_pages",
            lambda chemin, dpi, nombre=None: [np.full((HAUTEUR, LARGEUR), 255, dtype=np.uint8) for _ in range(pages)],
        )

    installer()
    return installer


def test_crop_correct_d_une_boite(page) -> None:
    moteur = FauxMoteur(lire("Étude des", "sols", confiance=0.8))
    champs = extraire_ocr(PDF_FACTICE, [zone("THEME", 20, 30, 120, 60)], moteur, PARAMETRES)
    assert moteur.formes == [(30, 100)]  # hauteur 60-30, largeur 120-20
    assert champs["theme"]["valeur"] == "Étude des sols"
    assert champs["theme"]["brut"] == "Étude des\nsols"
    assert champs["theme"]["confiance"] == pytest.approx(0.8)


def test_boite_qui_depasse_un_bord_est_ramenee_dans_la_page(page) -> None:
    moteur = FauxMoteur(lire("2019"))
    champs = extraire_ocr(PDF_FACTICE, [zone("ANNEE", 250, 150, 400, 300)], moteur, PARAMETRES)
    assert moteur.formes == [(HAUTEUR - 150, LARGEUR - 250)]
    assert champs["annee"]["valeur"] == "2019"


@pytest.mark.parametrize(
    "boite",
    [(100, 50, 102, 90), (100, 50, 100, 90), (100, 50, 140, 52), (100, 50, 140, 50)],
    ids=["largeur_2px", "largeur_nulle", "hauteur_2px", "hauteur_nulle"],
)
def test_boite_trop_petite_ou_nulle_laisse_le_champ_vide(page, boite) -> None:
    moteur = FauxMoteur(lire("ne doit pas etre lu"))
    champs = extraire_ocr(PDF_FACTICE, [zone("THEME", *boite)], moteur, PARAMETRES)
    assert moteur.formes == []  # le moteur n'est pas appelé
    assert champs["theme"] == _champs_vides()["theme"]


def test_boite_entierement_hors_page_laisse_le_champ_vide(page) -> None:
    moteur = FauxMoteur(lire("ne doit pas etre lu"))
    champs = extraire_ocr(PDF_FACTICE, [zone("AUTEURS", LARGEUR + 50, 10, LARGEUR + 100, 60)], moteur, PARAMETRES)
    assert moteur.formes == []
    assert champs["auteurs"] == _champs_vides()["auteurs"]


def test_ocr_qui_renvoie_du_vide_donne_un_champ_vide(page) -> None:
    moteur = FauxMoteur(ResultatOCR(), ResultatOCR())
    zones = [zone("THEME", 10, 10, 100, 40), zone("AUTEURS", 10, 60, 100, 90)]
    champs = extraire_ocr(PDF_FACTICE, zones, moteur, PARAMETRES)
    assert len(moteur.formes) == 2  # la zone a bien été lue
    assert champs["theme"] == {"valeur": "", "brut": "", "confiance": 0.0}
    assert champs["auteurs"] == {"valeur": [], "brut": "", "confiance": 0.0}


def test_aucune_zone_detectee_laisse_les_cinq_champs_vides(page) -> None:
    moteur = FauxMoteur(lire("ne doit pas etre lu"))
    champs = extraire_ocr(PDF_FACTICE, [], moteur, PARAMETRES)
    assert moteur.formes == []
    assert champs == _champs_vides()
    assert set(champs) == {"theme", "auteurs", "encadrants", "annee", "resume"}


def test_une_seule_zone_detectee_ne_remplit_que_ce_champ(page) -> None:
    moteur = FauxMoteur(lire("Année académique 2018-2019"))
    champs = extraire_ocr(PDF_FACTICE, [zone("ANNEE", 10, 150, 200, 180)], moteur, PARAMETRES)
    assert champs["annee"]["valeur"] == "2019"
    for nom in ("theme", "auteurs", "encadrants", "resume"):
        assert champs[nom] == _champs_vides()[nom]


def test_document_d_une_seule_page_n_invente_pas_de_resume(page) -> None:
    moteur = FauxMoteur(lire("Étude des sols"))
    champs = extraire_ocr(PDF_FACTICE, [zone("THEME", 10, 10, 200, 40)], moteur, PARAMETRES)
    assert len(moteur.formes) == 1  # seule la couverture est lue
    assert champs["resume"] == {"valeur": "", "brut": "", "confiance": None}


def test_le_texte_brut_est_conserve_a_cote_de_la_valeur_normalisee(page) -> None:
    brut = "Pr. MBALO Ana, Maître de Conférences\nDocteur KOLO Ben"
    moteur = FauxMoteur(lire(*brut.splitlines()))
    champs = extraire_ocr(PDF_FACTICE, [zone("ENCADRANTS", 10, 100, 250, 150)], moteur, PARAMETRES)
    assert champs["encadrants"]["valeur"] == ["MBALO Ana", "KOLO Ben"]
    assert champs["encadrants"]["brut"] == brut


def test_deux_boites_de_meme_classe_la_derniere_ecrase_la_premiere(page) -> None:
    """Décrit le comportement ACTUEL d'extraire_ocr (à confirmer avec le responsable technique)."""
    moteur = FauxMoteur(lire("Premier titre"), lire("Second titre"))
    zones = [zone("THEME", 10, 10, 100, 40), zone("THEME", 10, 60, 100, 90)]
    champs = extraire_ocr(PDF_FACTICE, zones, moteur, PARAMETRES)
    assert len(moteur.formes) == 2
    assert champs["theme"]["valeur"] == "Second titre"


def test_classe_inconnue_ne_doit_pas_interrompre_l_extraction(page) -> None:
    """Le nom YOLO « titre » est ramené à THEME par nom_canonique ; une classe hors contrat est ignorée."""
    moteur = FauxMoteur(lire("Étude des sols"))
    champs = extraire_ocr(PDF_FACTICE, [zone("titre", 10, 10, 100, 40), zone("logo", 10, 50, 100, 80)], moteur, PARAMETRES)
    assert champs["theme"]["valeur"] == "Étude des sols"
    assert len(moteur.formes) == 1


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract absent")
def test_tesseract_lit_un_mot_dessine_dans_le_crop(page, monkeypatch: pytest.MonkeyPatch) -> None:
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("L", (LARGEUR, HAUTEUR), 255)
    ImageDraw.Draw(image).text((20, 60), "MEMOIRE", fill=0, font=ImageFont.load_default(size=40))
    pixels = np.asarray(image)
    monkeypatch.setattr(extraire, "rendre_pages", lambda chemin, dpi, nombre=None: [pixels])
    champs = extraire_ocr(PDF_FACTICE, [zone("THEME", 0, 40, LARGEUR, 130)], MoteurTesseract(), PARAMETRES)
    assert "MEMOIRE" in champs["theme"]["brut"].upper()
