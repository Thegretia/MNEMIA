"""Version v1.2.0 : règles de couverture et lecture par colonnes corrigées sur de vrais documents (D23). Noms fictifs."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from reportlab.pdfgen import canvas

from integration_recette.version_publiee import verifier
from sous_axe_1_1_corpus.scan import facteur_a4
from sous_axe_1_3_detection.detecteurs import Ligne
from sous_axe_1_3_detection.regles_couverture_reelle import (
    CLES_V2,
    DATE_STAGE_V2,
    est_couverture,
    separer_libelles,
    zones_par_libelles,
)
from sous_axe_1_4_extraction.extraire import colonnes_ocr
from sous_axe_1_4_extraction.normalisation_couverture import personnes_par_colonnes, theme
from sous_axe_1_4_extraction.ocr import LigneOCR
from sous_axe_1_4_extraction.qualite_crops import couper_en_colonnes


def _ligne(texte: str, x: float, y: float) -> Ligne:
    return Ligne(texte, [x, y, x + 10 * len(texte), y + 20])


def test_nom_coupe_a_la_ligne_et_fonctions() -> None:
    gauche = ["Dr EXEMPLE EXEMPLE", "ALPHA", "Chargé de cours", "Dr. MODELE BETA", "Chargé de cours"]
    droite = ["FICTIF TEMOIN", "GAMMA", "Attaché Inspecteur General"]
    assert personnes_par_colonnes([gauche, droite], True) == ["EXEMPLE EXEMPLE ALPHA", "MODELE BETA", "FICTIF TEMOIN GAMMA"]


def test_fonction_sans_titre_jamais_prise_pour_un_nom() -> None:
    colonne = ["M FICTIF Delta", "Architecte logiciel à la Société", "Anonyme des Exemples du", "Cameroun"]
    assert personnes_par_colonnes([colonne], True) == ["FICTIF Delta"]


def test_libelle_rogne_ou_espace_ecarte() -> None:
    assert personnes_par_colonnes([["ADREUR PROFESSIONEL", "M.TEMOIN EPSILON", "Chef service IT"]], True) == ["TEMOIN EPSILON"]
    assert personnes_par_colonnes([["D r EXEMPLE ZETA", "M: TEMOIN Eta"]], True) == ["EXEMPLE ZETA", "TEMOIN Eta"]


def test_auteurs_sans_titre_un_par_ligne() -> None:
    lignes = ["EXEMPLE ALPHA", "MODELE BETA", "En vue de l'obtention du Diplôme du", "Matricule : 24G01234"]
    assert personnes_par_colonnes([lignes], False) == ["EXEMPLE ALPHA", "MODELE BETA"]


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("THEME CONCEPTION D'UN OUTIL", "CONCEPTION D'UN OUTIL"),
        ("SUJET : MISE EN PLACE | D'UN OUTIL |", "MISE EN PLACE D'UN OUTIL"),
        ("ETUDE D'UN RESEAU Efjectuë du 06 Février au 30 Juin 2023 à Exemple", "ETUDE D'UN RESEAU"),
        ("Analyse du 5 avril", "Analyse du 5 avril"),
    ],
)
def test_theme(brut: str, attendu: str) -> None:
    assert theme(brut) == attendu


def test_page_sans_couverture_reconnue() -> None:
    dedicace = [_ligne("DEDICACE", 400, 100), _ligne("A MA FAMILLE", 400, 200)]
    remerciements = [_ligne("REMERCIEMENTS", 400, 100), _ligne("Dr EXEMPLE, notre encadreur, pour ce travail", 100, 200)]
    couverture = [_ligne("THEME : ETUDE D'UN OUTIL", 100, 300), _ligne("Année académique : 2024-2025", 300, 900)]
    assert [est_couverture(x) for x in (dedicace, remerciements, couverture)] == [False, False, True]


def test_deux_colonnes_d_encadrants_et_encadrement_professionnel() -> None:
    lignes = [
        _ligne("Sous l’encadrement professionnel de :", 50, 600),
        _ligne("Sous l’encadrement académique de :", 700, 600),
        _ligne("M. TEMOIN Alpha", 50, 640),
        _ligne("Dr EXEMPLE Beta", 700, 640),
    ]
    zones = zones_par_libelles(lignes, 1200, 1000, 4, CLES_V2, DATE_STAGE_V2)
    zone = next(z for z in zones if z["classe"] == "ENCADRANTS")
    assert zone["x0"] < 60 and zone["x1"] > 840 and 620 < zone["y0"] < 640


def test_deux_libelles_lus_comme_une_ligne() -> None:
    assert [x.texte for x in separer_libelles([_ligne("ENCADREUR ACADEMIQUE ENCADREUR PROFESSIONNEL", 50, 600)])] == [
        "ENCADREUR ACADEMIQUE",
        "ENCADREUR PROFESSIONNEL",
    ]


def test_colonnes_separees_par_la_gouttiere() -> None:
    zone = np.full((100, 400), 255, dtype=np.uint8)
    zone[20:80, 10:150] = 0
    zone[20:80, 250:390] = 0
    gauche, droite = couper_en_colonnes(zone, 60)
    assert 150 <= gauche.shape[1] <= 250 and gauche.shape[1] + droite.shape[1] == 400
    # Un écart plus étroit que la gouttière demandée est un espace entre deux mots.
    assert len(couper_en_colonnes(zone, 120)) == 1


def test_lignes_d_ocr_regroupees_par_colonne() -> None:
    lignes = [LigneOCR("Dr A", [10, 0, 90, 10], 0.9), LigneOCR("M. B", [200, 0, 290, 10], 0.9), LigneOCR("ALPHA", [10, 20, 90, 30], 0.9)]
    assert colonnes_ocr(lignes) == "Dr A\nALPHA\fM. B"


def test_page_geante_ramenee_a_l_a4(tmp_path: Path) -> None:
    for nom, taille, attendu in (("a4", (595, 842), 1.0), ("photo", (1784, 2526), 1 / 3)):
        page = canvas.Canvas(str(tmp_path / f"{nom}.pdf"), pagesize=taille)
        page.drawString(50, 50, "x")
        page.save()
        assert facteur_a4(tmp_path / f"{nom}.pdf") == pytest.approx(attendu, abs=0.002)


def test_manifeste_v120_sans_nouveaux_poids() -> None:
    v110, v120 = verifier("v1.1.0")["composants"], verifier("v1.2.0")["composants"]
    assert v120["classification"] == v110["classification"]
    assert v120["detection"]["yolo"] == v110["detection"]["yolo"]
