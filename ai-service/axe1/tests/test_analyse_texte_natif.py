"""Typologie texte natif (sous-axe 1.4, tâche J1 de FOUODJI TAKO Prudencia)."""

from __future__ import annotations

from collections import Counter

import pymupdf

from sous_axe_1_4_extraction.analyse_texte_natif import (
    analyser_page,
    decider,
    lisibilite,
    nom_plausible,
    plages,
    titre_apres_etiquette,
)


def compte(**valeurs: int) -> Counter[str]:
    base = dict.fromkeys(["natif", "scan_ocr", "scan", "image_partielle", "illisible", "vectoriel", "peu_de_texte", "vide", "erreur"], 0)
    base.update(valeurs)
    return Counter(base)


def test_decision_document() -> None:
    assert decider(compte(natif=10), 10)[0] == "natif"
    assert decider(compte(scan=10), 10)[0] == "scan_pur"
    assert decider(compte(scan_ocr=9, scan=1), 10)[0] == "scan_avec_ocr"
    assert decider(compte(natif=5, scan=5), 10)[0] == "mixte_natif_scan"
    assert decider(compte(vide=4), 4)[0] == "non_identifie"
    assert decider(compte(erreur=4, natif=6), 10)[0] == "non_identifie"


def test_aides_texte() -> None:
    assert plages([1, 2, 3, 7, 9, 10]) == "1-3,7,9-10"
    assert lisibilite("Un texte lisible, propre.") == 1.0
    assert lisibilite("\ufffd\ufffd\ufffd ab") < 0.5
    assert nom_plausible("Dr Jean MARTIN") and nom_plausible("ALPHA Beta Gamma")
    assert not nom_plausible("présenté par") and not nom_plausible("")
    assert titre_apres_etiquette("Thème : Analyse des réseaux\nde capteurs\nPrésenté par").startswith("Analyse des réseaux")


def test_page_native_et_page_vide() -> None:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), "Mémoire de master en science des données. " * 20)
    doc.new_page()
    assert analyser_page(doc[0], False)[0] == "natif"
    assert analyser_page(doc[1], False)[0] == "vide"
