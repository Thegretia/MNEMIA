"""Test des crops natifs (tâche J3 de FOUODJI Prudencia) : verdicts et déformations de boîtes, sur un PDF fictif."""

from __future__ import annotations

from pathlib import Path

import pymupdf

from commun.corpus import DocumentCorpus
from sous_axe_1_4_extraction.extraire import ParametresExtraction
from sous_axe_1_4_extraction.tester_crops_natifs import CAS, evaluer, verdict

P = ParametresExtraction(72, 200, 0.005, "fond", 1)  # 72 dpi : boîtes en points
CHAMPS = {"theme": "Archivage intelligent", "auteurs": ["FICTIF Alpha"], "encadrants": ["EXEMPLE Beta"], "annee": "2025"}
LIGNES = {
    "THEME": ("Archivage intelligent", 200),
    "AUTEURS": ("FICTIF Alpha", 400),
    "ENCADRANTS": ("Pr EXEMPLE Beta", 450),
    "ANNEE": ("2025", 700),
}


def _document(tmp_path: Path) -> DocumentCorpus:
    chemin = tmp_path / "MNM-350001.pdf"
    boites = []
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=595, height=842)
        for classe, (texte, y) in LIGNES.items():
            page.insert_text((60, y), texte, fontsize=12)
            boites.append({"classe": classe, "x0": 55.0, "y0": y - 14.0, "x1": 250.0, "y1": y + 6.0})
        pdf.save(chemin)
    return DocumentCorpus(
        "MNM-350001", "memoire", "numerique", "", 2025, "g", 0, "validation", chemin, chemin, 595, 842, "", tuple(boites), CHAMPS
    )


def test_verdicts() -> None:
    assert verdict("Étude", "etude") == "ok"
    assert verdict("Étude des sols", "Étude") == "tronque"
    assert verdict(["A B"], ["A B", "C D"]) == "trop_large"
    assert verdict("x", "") == "vide" and verdict("", "") == "ok"
    assert verdict("abc", "xyz") == "faux"


def test_boite_parfaite_ou_legerement_decalee(tmp_path: Path) -> None:
    document = _document(tmp_path)
    for cas in ("parfait", "decale_leger"):
        r = evaluer([document], lambda d, f=CAS[cas]: [f(b, d.largeur, d.hauteur) for b in d.boites], P)  # type: ignore[misc]
        assert r["part_ok"] == 1.0, (cas, r)


def test_boite_trop_large_deborde_sur_la_zone_voisine(tmp_path: Path) -> None:
    r = evaluer([_document(tmp_path)], lambda d: [CAS["trop_large"](b, d.largeur, d.hauteur) for b in d.boites], P)
    assert r["par_zone"]["AUTEURS"]["ok"] == 0 and r["par_zone"]["THEME"]["ok"] == 1


def test_boite_serree_ou_absente_jamais_de_texte_invente(tmp_path: Path) -> None:
    document = _document(tmp_path)
    serree = evaluer([document], lambda d: [CAS["trop_serre"](b, d.largeur, d.hauteur) for b in d.boites], P)
    assert serree["verdicts"]["trop_large"] == 0 and serree["verdicts"]["ok"] < 4
    assert evaluer([document], lambda d: [], P)["verdicts"]["vide"] == 4
