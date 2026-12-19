from pathlib import Path

import cv2
import numpy as np
import pytest

from sous_axe_1_4_extraction.benchmark_ocr import charger_image, mesurer, selectionner_images, synthese
from sous_axe_1_4_extraction.ocr import ResultatOCR


class MoteurFictif:
    nom = "fictif"

    def __init__(self) -> None:
        self.appels = 0

    def reconnaitre(self, image: np.ndarray) -> ResultatOCR:
        self.appels += 1
        return ResultatOCR()


def ecrire_pages(dossier: Path, n: int) -> None:
    for i in range(n):
        cv2.imwrite(str(dossier / f"page_{i:02d}.png"), np.full((20, 30), 200 + i, dtype=np.uint8))


def test_echauffement_ecarte_des_mesures() -> None:
    moteur = MoteurFictif()
    images = [np.zeros((5, 5), dtype=np.uint8)] * 3
    mesures = mesurer(moteur, images, repetitions=4, echauffement=2)
    assert moteur.appels == 2 + 3 * 4
    assert len(mesures) == 3
    assert all(len(m["cpu_s"]) == 4 for m in mesures)


def test_synthese_sur_les_medianes() -> None:
    mesures = [{"cpu_s": [1.0, 3.0, 2.0], "ecoule_s": [1.0, 3.0, 2.0]}, {"cpu_s": [4.0, 4.0, 4.0], "ecoule_s": [4.0, 4.0, 4.0]}]
    resultat = synthese(mesures)
    assert resultat["n_images"] == 2
    assert resultat["cpu_s_par_page"]["moyenne"] == pytest.approx(3.0)
    assert resultat["cpu_s_par_page_max"] == pytest.approx(4.0)


def test_selection_deterministe(tmp_path: Path) -> None:
    ecrire_pages(tmp_path, 10)
    assert selectionner_images(tmp_path, 4, graine=7) == selectionner_images(tmp_path, 4, graine=7)
    assert len(selectionner_images(tmp_path, 4, graine=7)) == 4
    assert len(selectionner_images(tmp_path, None, graine=7)) == 10


def test_image_illisible_refusee(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        charger_image(tmp_path / "absente.png", "aucun")
