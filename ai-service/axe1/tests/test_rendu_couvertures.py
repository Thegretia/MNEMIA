"""Rendu et contrôle des pages de garde (sous-axe 1.1, tâche J1 de MENEHENOUE Cyrielle)."""

from __future__ import annotations

import csv
from pathlib import Path

import pymupdf

from sous_axe_1_1_corpus.generateurs.rendu_couvertures import alertes_qualite, main, score


def test_regles() -> None:
    assert score("MÉMOIRE de fin d'études, Thème : x, encadré par, Année 2024".replace("É", "é")) >= 4
    assert alertes_qualite("numerique", 5, 500, 200, 60, False) == []
    assert alertes_qualite("scan_sans_texte", 0, 50, 80, 20, True) == [
        "OCR_requis_page_a_confirmer",
        "flou",
        "sombre",
        "peu_contraste",
        "paysage_a_pivoter",
    ]


def test_rendu_choisit_la_couverture(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 100), "Remerciements a toute la famille et aux amis.", fontsize=12)
    couverture = doc.new_page()
    couverture.insert_textbox(
        pymupdf.Rect(60, 60, 540, 600),
        "Universite de Douala\nEcole nationale polytechnique\nMemoire de master\nTheme : etude\nEncadre par Dr X\nAnnee 2024",
        fontsize=16,
    )
    doc.save(tmp_path / "src" / "m.pdf")
    (tmp_path / "src" / "casse.pdf").write_bytes(b"pas un pdf")
    lignes = {ligne["fichier"]: ligne for ligne in main(tmp_path / "src", tmp_path / "out")}
    assert lignes["m.pdf"]["page_couverture"] == 2 and lignes["m.pdf"]["type"] == "numerique"
    assert lignes["casse.pdf"]["alertes"].startswith("ERREUR")
    assert (tmp_path / "out" / "m_p2.jpg").exists()
    with open(tmp_path / "out" / "controle_qualite.csv", newline="", encoding="utf-8") as flux:
        assert len(list(csv.DictReader(flux))) == 2
