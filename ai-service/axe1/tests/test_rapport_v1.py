"""Tests du rapport de 5 pages de la version 1.0."""

from __future__ import annotations

from pathlib import Path

import pytest

from integration_recette import rapport_v1


def test_rapport_ne_depasse_pas_cinq_pages(tmp_path: Path) -> None:
    sortie = rapport_v1.construire(tmp_path / "rapport.pdf")
    assert 1 <= rapport_v1.nombre_de_pages(sortie) <= rapport_v1.PAGES_MAX


def test_rapport_sans_marque_typographique_interdite(tmp_path: Path) -> None:
    pypdf = pytest.importorskip("pypdf")
    sortie = rapport_v1.construire(tmp_path / "rapport.pdf")
    texte = "".join(page.extract_text() for page in pypdf.PdfReader(str(sortie)).pages)
    for interdit in ("\u2014", "\u2013", "\u2192", "\u2713"):
        assert interdit not in texte


def test_section_reelles_sans_inventaire(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rapport_v1, "REELLES", tmp_path / "absent")
    r = rapport_v1.Rapport()
    rapport_v1.section_reelles(r)
    assert any("pas disponibles" in getattr(e, "text", "") for e in r.elements)
