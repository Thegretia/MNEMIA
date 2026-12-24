"""Remise à l'endroit des pages tournées : lecture de l'OSD, sens de rotation, seuil de confiance, expérience."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from commun import orientation as o
from integration_recette.jeu_demonstration import generer
from sous_axe_1_1_corpus.scan import rendre_pages
from sous_axe_1_4_extraction.experience_orientation import bilan, rotation_finale, wilson

SORTIE_OSD = "Page number: 0\nOrientation in degrees: 270\nRotate: 90\nOrientation confidence: 3.41\nScript: Latin\n"


def test_lecture_de_la_sortie_osd() -> None:
    assert o.lire_sortie_osd(SORTIE_OSD) == o.Orientation(90, 3.41)
    with pytest.raises(ValueError):
        o.lire_sortie_osd("Script: Latin")


def test_tourner_dans_le_sens_horaire() -> None:
    image = Image.new("L", (40, 10), 255)
    image.putpixel((0, 0), 0)  # coin haut gauche
    tournee = o.tourner(image, 90)
    assert tournee.size == (10, 40)
    assert tournee.getpixel((9, 0)) == 0  # rotation horaire : le coin haut gauche passe en haut à droite
    assert o.tourner(image, 0) is image


def test_seuil_de_confiance(monkeypatch: pytest.MonkeyPatch) -> None:
    image = Image.new("L", (40, 10), 255)
    monkeypatch.setattr(o, "estimer_orientation", lambda _: o.Orientation(180, 1.0))
    assert o.remettre_a_l_endroit(image, 2.0) == (image, 0)
    monkeypatch.setattr(o, "estimer_orientation", lambda _: o.Orientation(180, 5.0))
    assert o.remettre_a_l_endroit(image, 2.0)[1] == 180
    monkeypatch.setattr(o, "estimer_orientation", lambda _: None)
    assert o.remettre_a_l_endroit(image, 2.0) == (image, 0)


def test_page_reelle_tournee_puis_remise(tmp_path: Path) -> None:
    """Couverture synthétique rendue, tournée d'un quart de tour : Tesseract indique la rotation inverse."""
    generer(tmp_path, 1)
    page = rendre_pages(tmp_path / "MNM-300001.pdf", 150, 1)[0].convert("L")
    estimation = o.estimer_orientation(o.tourner(page, 90))
    assert estimation is not None and estimation.rotation == 270


def test_regles_de_l_experience() -> None:
    assert rotation_finale(90, 270, 3.0, 2.0) == 0
    assert rotation_finale(90, 270, 1.0, 2.0) == 90
    assert rotation_finale(0, 180, 3.0, 2.0) == 180
    mesures: list[dict[str, Any]] = [
        {"angle": 0, "rotation": 0, "confiance": 5.0},
        {"angle": 90, "rotation": 270, "confiance": 5.0},
        {"angle": 180, "rotation": None, "confiance": None},
    ]
    resultat = bilan(mesures, 2.0)
    assert resultat["tournees_remises"]["succes"] == 1 and resultat["droites_tournees_a_tort"]["cas"] == 0
    bas, haut = wilson(9, 10)
    assert 0.5 < bas < 0.9 < haut <= 1.0


def test_rotation_refusee_si_la_page_se_lit_moins_bien(monkeypatch: pytest.MonkeyPatch) -> None:
    from PIL import Image

    from commun import orientation

    droite = Image.new("L", (10, 20), 255)
    monkeypatch.setattr(orientation, "estimer_orientation", lambda _: orientation.Orientation(90, 1.0))
    # La page tournée est large de 20 pixels : la lisibilité simulée favorise tantôt la page d'origine, tantôt la page tournée.
    monkeypatch.setattr(orientation, "lisibilite", lambda page: float(page.height))
    assert orientation.remettre_a_l_endroit(droite, 0.5, verifier=True) == (droite, 0)
    assert orientation.remettre_a_l_endroit(droite, 0.5)[1] == 90
    monkeypatch.setattr(orientation, "lisibilite", lambda page: float(page.width))
    assert orientation.remettre_a_l_endroit(droite, 0.5, verifier=True)[1] == 90
