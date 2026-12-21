import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from sous_axe_1_4_extraction import benchmark_ocr as bench
from sous_axe_1_4_extraction.environnement_ocr import diagnostiquer_tesseract, forcer_cpu
from sous_axe_1_4_extraction.ocr import LigneOCR, ResultatOCR


class MoteurFictif:
    """Moteur sans dépendance : renvoie un texte fixe, pour tester la mécanique de mesure."""

    nom = "fictif"

    def __init__(self) -> None:
        self.appels = 0

    def reconnaitre(self, image: np.ndarray) -> ResultatOCR:
        self.appels += 1
        return ResultatOCR([LigneOCR("texte", [0, 0, 1, 1], 0.9)])


def test_generation_deterministe_et_sensible_a_la_graine() -> None:
    a, b = bench.generer_page(3, 42), bench.generer_page(3, 42)
    assert a.verite == b.verite
    assert np.array_equal(a.image, b.image)
    assert bench.generer_page(3, 43).verite != a.verite
    assert bench.generer_page(4, 42).verite != a.verite


def test_zones_valides_et_dans_la_page() -> None:
    page = bench.generer_page(0, 1)
    assert set(page.zones) == set(bench.CHAMPS)
    for x0, y0, x1, y1 in page.zones.values():
        assert 0 <= x0 < x1 <= bench.LARGEUR_PAGE
        assert 0 <= y0 < y1 <= bench.HAUTEUR_PAGE
    assert page.image.shape == (bench.HAUTEUR_PAGE, bench.LARGEUR_PAGE)


def test_empreinte_des_verites_stable() -> None:
    pages = [bench.generer_page(i, 7) for i in range(3)]
    assert (
        bench.empreintes_jeu(pages)["verites_sha256"]
        == bench.empreintes_jeu([bench.generer_page(i, 7) for i in range(3)])["verites_sha256"]
    )


def test_agregation_prend_la_mediane_des_repetitions_par_page() -> None:
    mesures = [
        {"mode": "zones", "page_id": "a", "ecoule_s": 1.0},
        {"mode": "zones", "page_id": "a", "ecoule_s": 3.0},
        {"mode": "zones", "page_id": "a", "ecoule_s": 2.0},
        {"mode": "zones", "page_id": "b", "ecoule_s": 10.0},
        {"mode": "zones", "page_id": "b", "ecoule_s": 10.0},
        {"mode": "page_entiere", "page_id": "a", "ecoule_s": 99.0},
    ]
    assert bench.medianes_par_page(mesures, "zones", "ecoule_s") == {"a": 2.0, "b": 10.0}
    resume = bench.agreger(mesures, "zones", "ecoule_s")
    assert resume["n"] == 2
    assert resume["max"] == 10.0
    assert resume["mediane"] == pytest.approx(6.0)


def test_agregation_une_seule_page_ne_produit_pas_de_nan() -> None:
    resume = bench.agreger([{"mode": "zones", "page_id": "a", "ecoule_s": 1.0}], "zones", "ecoule_s")
    assert resume["ic_bas"] is None
    assert resume["mediane"] == 1.0


def test_benchmark_moteur_fictif_compte_les_mesures() -> None:
    moteur = MoteurFictif()
    pages = [bench.generer_page(i, 1) for i in range(2)]
    resultat = bench.benchmarker_moteur(moteur, pages, repetitions=2, echauffement=1)
    # 2 pages x 2 répétitions x 2 modes
    assert len(resultat["mesures"]) == 8
    # 1 premier appel + 1 échauffement, puis 4 pages-répétitions x (4 zones + 1 page entière)
    assert moteur.appels == 2 * 4 + 4 * 5
    assert all(m["ecoule_s"] >= 0 for m in resultat["mesures"])
    assert resultat["cer_zones_moyen"] is not None


def test_dossier_sans_zones_ne_mesure_que_la_page_entiere(tmp_path: Path) -> None:
    from PIL import Image

    Image.fromarray(np.full((300, 200), 255, dtype=np.uint8)).save(tmp_path / "doc_001.png")
    pages = bench.charger_dossier(tmp_path, limite=5)
    resultat = bench.benchmarker_moteur(MoteurFictif(), pages, repetitions=2, echauffement=0)
    assert {m["mode"] for m in resultat["mesures"]} == {"page_entiere"}
    assert resultat["cer_zones_moyen"] is None


def test_dossier_vide_est_refuse(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        bench.charger_dossier(tmp_path, limite=5)


def test_verdict_o5() -> None:
    moteurs: dict[str, Any] = {
        "rapide": {"statut": "ok", "zones": {"ecoule_s": {"max": 2.0}}},
        "lent": {"statut": "ok", "zones": {"ecoule_s": {"max": 45.0}}},
        "absent": {"statut": "indisponible"},
    }
    verdict = bench.objectif_o5(moteurs, 30.0)
    assert verdict["rapide"]["zones"]["atteint"] is True
    assert verdict["lent"]["zones"]["atteint"] is False
    assert "absent" not in verdict


def test_moteur_indisponible_est_signale_sans_planter(monkeypatch: pytest.MonkeyPatch) -> None:
    faux = {"tesseract": {"disponible": False, "probleme": "absent pour le test"}, "easyocr": {"disponible": False, "probleme": "idem"}}
    monkeypatch.setattr(bench, "diagnostic_complet", lambda langue, fils: {"machine": {}, **faux})
    rapport, mesures = bench.executer_benchmark(["tesseract", "easyocr"], [bench.generer_page(0, 1)], 1, 0, 1, 1, "synthetique", True)
    assert rapport["moteurs"]["tesseract"] == {"statut": "indisponible", "raison": "absent pour le test"}
    assert mesures == []


def test_forcer_cpu_masque_les_gpu_et_fixe_les_fils(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "0")
    forcer_cpu(2)
    import os

    assert os.environ["CUDA_VISIBLE_DEVICES"] == ""
    assert os.environ["OMP_THREAD_LIMIT"] == "2"


def test_diagnostic_tesseract_a_les_cles_attendues() -> None:
    info = diagnostiquer_tesseract("fra")
    assert "disponible" in info
    if not info["disponible"]:
        assert "probleme" in info


def _tesseract_fra_pret() -> bool:
    return shutil.which("tesseract") is not None and diagnostiquer_tesseract("fra")["disponible"]


@pytest.mark.skipif(not _tesseract_fra_pret(), reason="Tesseract avec langue fra absent")
def test_benchmark_tesseract_reel_lit_correctement_les_zones() -> None:
    pages = [bench.generer_page(i, 5) for i in range(2)]
    rapport, mesures = bench.executer_benchmark(["tesseract"], pages, 1, 0, 1, 5, "synthetique", True)
    t = rapport["moteurs"]["tesseract"]
    assert t["statut"] == "ok"
    assert t["zones"]["ecoule_s"]["mediane"] > 0
    assert t["cer_zones_moyen"] < 0.15
    assert len(mesures) == 2 * 2
