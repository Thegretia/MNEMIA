"""Contrôles des couvertures et des crops (tâches J1 et J4 de NOUMEDEM), sur des images fabriquées."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from sous_axe_1_1_corpus.controles.coherence_couvertures import controler
from sous_axe_1_4_extraction.qualite_crops import qualite, texte_sombre


def _page(texte: str, largeur: int = 420, hauteur: int = 594, y: int = 200) -> Image.Image:
    image = Image.new("RGB", (largeur, hauteur), "white")
    dessin = ImageDraw.Draw(image)
    dessin.rectangle([60, y, 360, y + 60], fill="black")
    dessin.text((80, 300), texte, fill="black")
    return image


def test_couvertures_saines_et_anomalies(tmp_path: Path) -> None:
    _page("a").save(tmp_path / "MNM-350001.png")
    _page("a").save(tmp_path / "MNM-350002.png")
    _page("b", y=450).save(tmp_path / "MNM-350003.png")
    saines = controler(sorted(tmp_path.glob("*.png")))
    assert saines["conforme"] and saines["anomalies"] == {} and saines["images_dans_un_groupe"] == 2
    _page("c", largeur=594, hauteur=420).save(tmp_path / "MNM-350004.png")
    Image.new("RGB", (420, 594), "white").save(tmp_path / "MNM-350005.png")
    (tmp_path / "MNM-350006.png").write_bytes(b"x")
    bilan = controler(sorted(tmp_path.glob("*.png")))
    assert not bilan["conforme"]
    assert bilan["identifiants"]["paysage"] == ["MNM-350004"] and bilan["identifiants"]["quasi_vide"] == ["MNM-350005"]
    assert bilan["identifiants"]["illisible"] == ["MNM-350006"]


def test_qualite_des_crops() -> None:
    crop = np.asarray(_page("Thème").convert("L"))[190:330, 50:400]
    assert qualite(crop).statut == "ok"
    assert qualite(np.full((40, 200), 255, np.uint8)).statut == "quasi_vide"
    assert qualite(np.zeros((40, 200), np.uint8)).statut == "trop_noir"
    assert qualite(np.zeros((5, 200), np.uint8)).statut == "trop_petit"


def test_bandeau_sombre_inverse_une_seule_fois() -> None:
    image = Image.new("L", (400, 80), 30)
    ImageDraw.Draw(image).text((20, 30), "CONCEPTION D'UNE PLATEFORME", fill=240)
    sombre = np.asarray(image)
    clair = texte_sombre(sombre)
    assert clair.mean() > 200 and np.array_equal(texte_sombre(clair), clair)
