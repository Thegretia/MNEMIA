"""Géométrie des boîtes et galerie des erreurs, sur des pages fabriquées."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from commun.config import RACINE_AXE1
from sous_axe_1_3_detection import geometrie_et_erreurs as ge
from sous_axe_1_3_detection.donnees_detection import Couverture


def _b(classe: str, x0: float, y0: float, x1: float, y1: float) -> dict[str, Any]:
    return {"classe": classe, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "confiance": 1.0}


def _page(tmp_path: Path, boites: list[dict[str, Any]]) -> Couverture:
    image = tmp_path / "MNM-350001.png"
    Image.new("L", (1000, 1400), 255).save(image)
    return Couverture("MNM-350001", image, 1000, 1400, "scan", image, 0, boites)


def test_anomalies_de_geometrie(tmp_path: Path) -> None:
    saine = _page(tmp_path, [_b("THEME", 100, 100, 900, 200), _b("ANNEE", 400, 1200, 600, 1240)])
    assert ge.geometrie([saine])["anomalies"] == {}
    fautive = _page(tmp_path, [_b("THEME", 100, 100, 1100, 200), _b("AUTEURS", 100, 150, 900, 250), _b("ANNEE", 5, 5, 5, 9)])
    assert ge.geometrie([fautive])["anomalies"] == {"boite_vide": 1, "hors_de_la_page": 1, "recouvrement": 1}


def test_galerie_hors_du_depot(tmp_path: Path) -> None:
    page = _page(tmp_path, [_b("THEME", 100, 100, 900, 200), _b("ANNEE", 400, 1200, 600, 1240)])

    class Detecteur:
        def predire(self, couverture: Couverture) -> list[dict[str, Any]]:
            return [_b("THEME", 100, 100, 900, 205), _b("AUTEURS", 10, 900, 90, 950)]

    sortie = tmp_path / "galerie"
    assert ge.galerie([page], Detecteur(), 0.25, sortie) == {"ANNEE aucune_boite": 1, "AUTEURS faux_positif": 1}
    assert (sortie / "ANNEE_aucune_boite_MNM-350001.png").is_file() and len((sortie / "index.csv").read_text().splitlines()) == 3
    with pytest.raises(PermissionError):
        ge.galerie([page], Detecteur(), 0.25, RACINE_AXE1 / "resultats" / "galerie")
