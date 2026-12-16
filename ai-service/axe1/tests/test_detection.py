from pathlib import Path

import pytest

from sous_axe_1_3_detection.detecteurs import Ligne, ZonesFixes, meilleure_par_classe, zones_par_regles
from sous_axe_1_3_detection.donnees_detection import Couverture, ligne_yolo


def _couverture(boites: list[dict]) -> Couverture:
    return Couverture("MNM-000001", Path("x.png"), 1000, 1400, "numerique", Path("x.pdf"), 1, boites)


def test_ligne_yolo_normalisee() -> None:
    ligne = ligne_yolo({"classe": "ANNEE", "x0": 100, "y0": 200, "x1": 300, "y1": 260}, 1000, 1000)
    assert ligne == "3 0.200000 0.230000 0.200000 0.060000"


def test_zones_fixes_mediane() -> None:
    boites = [{"classe": c, "x0": 10, "y0": 10, "x1": 20, "y1": 20} for c in ("THEME", "AUTEURS", "ENCADRANTS", "ANNEE")]
    fixes = ZonesFixes()
    fixes.ajuster([_couverture(boites)])
    predites = fixes.predire(_couverture([]))
    assert len(predites) == 4
    assert predites[0]["x0"] == pytest.approx(10)


def test_regles_sur_une_couverture_type() -> None:
    lignes = [
        Ligne("Université de Démonstration MNEMIA", [300, 50, 700, 70]),
        Ligne("Mémoire de Master en Chimie", [320, 150, 680, 170]),
        Ligne("Étude des argiles naturelles", [200, 300, 800, 340]),
        Ligne("Présenté par :", [420, 500, 580, 520]),
        Ligne("MBALO Ana", [430, 530, 570, 550]),
        Ligne("Sous la direction de :", [400, 620, 600, 640]),
        Ligne("Pr KOLO Ben", [430, 650, 570, 670]),
        Ligne("Année académique 2019-2020", [380, 1200, 620, 1220]),
    ]
    zones = {z["classe"]: z for z in zones_par_regles(lignes, 1000, 1400, 0)}
    assert set(zones) == {"THEME", "AUTEURS", "ENCADRANTS", "ANNEE"}
    assert zones["AUTEURS"]["y0"] == 530 and zones["AUTEURS"]["y1"] == 550
    assert zones["THEME"]["y0"] == 300


def test_une_boite_par_classe_au_dessus_du_seuil() -> None:
    boites = [
        {"classe": "THEME", "x0": 0, "y0": 0, "x1": 1, "y1": 1, "confiance": 0.3},
        {"classe": "THEME", "x0": 0, "y0": 0, "x1": 2, "y1": 2, "confiance": 0.9},
        {"classe": "ANNEE", "x0": 0, "y0": 0, "x1": 1, "y1": 1, "confiance": 0.1},
    ]
    retenues = meilleure_par_classe(boites, 0.25)
    assert len(retenues) == 1 and retenues[0]["confiance"] == 0.9
