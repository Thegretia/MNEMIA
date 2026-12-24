"""Typologie numérique / scanné, doublons et lisibilité (sous-axe 1.1, tâche J1 de KWARISSA LADA Lydia)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pymupdf
import pytest
from outils_corpus_reel import image_page, pdf_scan, pdf_texte

from sous_axe_1_1_corpus.manifeste.inventaire import inventorier
from sous_axe_1_1_corpus.manifeste.typologie import analyser, bilan, classer_document, classer_page, pages_echantillon

AUTRE = "Rapport de stage en génie civil sur le béton armé et la résistance des poutres soumises à la flexion. "


def test_regles_de_page_et_de_document() -> None:
    assert classer_page(1500, 0.0) == "texte"
    assert classer_page(57, 0.91) == "scan"  # couverture Word posée sur une image pleine page
    assert classer_page(1500, 0.95) == "scan_ocr"
    assert classer_page(0, 0.1) == "vide"
    assert classer_document(["texte"] * 10) == ("numerique", 0.0)
    assert classer_document(["scan"] * 9 + ["vide"]) == ("scanne", 1.0)
    assert classer_document(["scan"] * 5 + ["texte"] * 5)[0] == "mixte"
    assert classer_document(["vide"]) == ("vide", 0.0)
    assert pages_echantillon(5) == [0, 1, 2, 3, 4]
    assert pages_echantillon(100)[0] == 0 and pages_echantillon(100)[-1] == 99 and len(pages_echantillon(100)) == 20


@pytest.fixture(scope="module")
def corpus(tmp_path_factory: pytest.TempPathFactory) -> Path:
    racine = tmp_path_factory.mktemp("typologie")
    pdf_texte(racine / "num" / "memoire.pdf", pages=4, graine=1)
    (racine / "copies").mkdir()
    shutil.copy(racine / "num" / "memoire.pdf", racine / "copies" / "memoire.pdf")
    pdf_texte(racine / "num" / "memoire_resauve.pdf", pages=4, graine=2)  # même texte, octets différents
    pdf_texte(racine / "num" / "premiere de couverture X.pdf", pages=6, graine=3, texte=AUTRE)
    pdf_scan(racine / "scan" / "scan_200.pdf", pages=2, dpi=200, graine=10)
    pdf_scan(racine / "scan" / "scan_100.pdf", pages=2, dpi=100, graine=20)
    pdf_scan(racine / "scan" / "couverture_image.pdf", pages=1, dpi=150, graine=30, texte_cache="THEME court")
    doc = pymupdf.open()
    for source in (racine / "num" / "memoire.pdf", racine / "scan" / "scan_200.pdf"):
        with pymupdf.open(source) as autre:
            doc.insert_pdf(autre)
    doc.save(racine / "scan" / "mixte.pdf")
    (racine / "img").mkdir()
    image_page(620, 877, graine=5, flou=True).save(racine / "img" / "page.jpg")
    (racine / "num" / "vide.pdf").write_bytes(b"")
    return racine


@pytest.fixture(scope="module")
def resultat(corpus: Path) -> tuple[dict, list]:
    lignes, anomalies = analyser(corpus, inventorier(corpus))
    return {rec["chemin_relatif"]: rec for rec in lignes}, anomalies


def test_types(resultat: tuple[dict, list]) -> None:
    par = resultat[0]
    assert par["num/memoire.pdf"]["type_document"] == "numerique"
    assert par["scan/scan_200.pdf"]["type_document"] == "scanne"
    assert par["scan/couverture_image.pdf"]["type_document"] == "scanne"
    assert par["scan/mixte.pdf"]["type_document"] == "mixte"
    assert par["img/page.jpg"]["type_document"] == "image"
    assert par["num/vide.pdf"]["type_document"] == "non_analysable"
    assert par["num/vide.pdf"]["lisibilite"] == "illisible"
    assert all(rec["type_document"] for rec in par.values()), "chaque fichier reçoit un type"


def test_lisibilite(resultat: tuple[dict, list]) -> None:
    par = resultat[0]
    assert par["scan/scan_200.pdf"]["lisibilite"] == "lisible"
    assert par["scan/scan_200.pdf"]["dpi_min"] == 200
    assert "resolution_faible" in par["scan/scan_100.pdf"]["motifs_lisibilite"]
    assert "flou" in par["img/page.jpg"]["motifs_lisibilite"]


def test_doublons_et_anomalies(resultat: tuple[dict, list]) -> None:
    par, anomalies = resultat
    codes = {(a["chemin_relatif"], a["code"]) for a in anomalies}
    assert ("copies/memoire.pdf", "doublon_exact") in codes
    assert par["num/memoire_resauve.pdf"]["quasi_doublon_de"] == par["num/memoire.pdf"]["document_id"]
    assert ("num/premiere de couverture X.pdf", "nom_incoherent") in codes
    assert ("scan/couverture_image.pdf", "page_unique") in codes
    assert ("scan/mixte.pdf", "type_mixte") in codes
    assert ("num/vide.pdf", "fichier_vide") in codes
    resume = bilan(list(par.values()), anomalies)
    assert resume["fichiers"] == len(par) and "memoire" not in str(resume["anomalies"])
