"""Diagnostic par zone et resserrage des boîtes (méthodes de TCHATCHOUANG Aelle), sur des pages fabriquées."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image

from commun.config import RACINE_AXE1
from commun.fichiers_json import lire_json
from sous_axe_1_3_detection import diagnostic_zones as dz
from sous_axe_1_3_detection.format_yolo.resserrage_boites import resserrer, zone_encadrants


def _b(classe: str, x0: float, y0: float, x1: float, y1: float, confiance: float = 0.9) -> dict[str, Any]:
    return {"classe": classe, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "confiance": confiance}


def test_quatre_categories() -> None:
    zone = _b("THEME", 0, 0, 100, 20)
    assert dz.categorie(zone, [_b("THEME", 0, 0, 100, 22)]) == "trouvee"
    assert dz.categorie(zone, [_b("AUTEURS", 0, 0, 100, 20), _b("THEME", 50, 0, 150, 20)]) == "autre_classe"
    assert dz.categorie(zone, [_b("THEME", 50, 0, 150, 20)]) == "mal_placee"
    assert dz.categorie(zone, [_b("THEME", 0, 200, 100, 220)]) == "aucune_boite"


def test_bilan_sur_un_jeu_yolo(tmp_path: Path) -> None:
    images, labels = tmp_path / "i", tmp_path / "l"
    images.mkdir()
    labels.mkdir()
    Image.new("L", (1000, 1000), 255).save(images / "MNM-350001.png")
    (labels / "MNM-350001.txt").write_text("0 0.5 0.5 0.4 0.1\n3 0.5 0.9 0.2 0.04\n")
    couvertures = dz.charger_jeu(images, labels)
    bilan = dz.bilan(couvertures, {"MNM-350001": [_b("THEME", 300, 450, 700, 550), _b("ANNEE", 0, 0, 50, 50, 0.3)]})
    assert bilan["ap50_par_classe"] == {"THEME": 1.0, "AUTEURS": None, "ENCADRANTS": None, "ANNEE": 0.0}
    assert bilan["map50"] == 0.5 and bilan["diagnostic"]["total"]["trouvee"] == 1 and bilan["boites_par_page_confiance_025"] == 2
    (labels / "MNM-350001.txt").unlink()
    with pytest.raises(ValueError, match="absente"):
        dz.charger_jeu(images, labels)


def _page(fond: int = 255, encre: int = 0) -> np.ndarray:
    """Deux lignes de « lettres » larges de 6 px séparées de 4 px."""
    page = np.full((400, 1240), fond, np.uint8)
    for haut, droite in ((100, 700), (130, 650)):
        for x in range(300, droite, 10):
            page[haut : haut + 20, x : x + 6] = encre
    return page


@pytest.mark.parametrize(("fond", "encre"), [(255, 0), (20, 240)])
def test_resserrage_sur_le_texte(fond: int, encre: int) -> None:
    boite, alertes = resserrer(_page(fond, encre), (200, 60, 900, 200))
    assert boite == (294.0, 94.0, 702.0, 156.0)
    assert ("fond sombre : texte clair supposé" in alertes) == (fond == 20)


def test_alertes_du_resserrage() -> None:
    assert resserrer(_page(), (200, 60, 900, 200))[1] == []
    assert "texte coupé à gauche" in resserrer(_page(), (403, 60, 900, 200))[1]
    assert resserrer(np.full((400, 1240), 255, np.uint8), (200, 60, 900, 200))[1] == ["aucun texte trouvé"]
    encadree = _page()
    encadree[180:183, :] = 0
    boite, alertes = resserrer(encadree, (200, 60, 900, 200))
    assert boite[3] == 156.0 and "trait continu ignoré (cadre, ligne)" in alertes


def test_une_boite_par_zone_encadrants() -> None:
    blocs = [(100.0, 500.0, 300.0, 560.0), (700.0, 500.0, 900.0, 560.0)]
    assert zone_encadrants(blocs, [(400.0, 900.0, 600.0, 930.0)]) == [(100.0, 500.0, 900.0, 560.0)]
    assert zone_encadrants(blocs, [(400.0, 510.0, 600.0, 540.0)]) == blocs


def test_bilan_publie_coherent() -> None:
    reel = lire_json(RACINE_AXE1 / "resultats" / "1_3_detection" / "yolov8n_synthetique" / "bilan.json")["vraies_pages"]
    par_classe = [v for k, v in reel["diagnostic"].items() if k in {"theme", "auteurs", "encadrants", "annee"}]
    for categorie in dz.CATEGORIES:
        assert sum(c[categorie] for c in par_classe) == reel["diagnostic"]["total"][categorie]
    assert sum(reel["diagnostic"]["total"].values()) == reel["zones"] == 130
