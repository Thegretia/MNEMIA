"""Audit des images d'entrée du classifieur (tâche J2 de KWARISSA)."""

from __future__ import annotations

from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from sous_axe_1_1_corpus.controles.audit_images import anomalies_absolues, anomalies_du_lot, auditer, mesurer

LARGEUR, HAUTEUR = 1240, 1754


def _page(decalage_x: int = 0, taille: tuple[int, int] = (LARGEUR, HAUTEUR), texte: bool = True) -> np.ndarray:
    image = Image.new("L", taille, 255)
    dessin = ImageDraw.Draw(image)
    if texte:
        for k in range(14):
            y = 300 + 60 * k
            dessin.rectangle([200 + decalage_x, y, 1000 + decalage_x, y + 22], fill=20)
    return np.asarray(image)


def test_page_propre_sans_anomalie() -> None:
    mesures = mesurer(_page())
    assert anomalies_absolues(mesures) == []
    assert 0.15 < mesures["marge_gauche"] < 0.17 and mesures["part_encre"] > 0.05


def test_page_vide() -> None:
    assert "page quasi vide" in anomalies_absolues(mesurer(_page(texte=False)))


def test_page_mal_cadree() -> None:
    anomalies = anomalies_absolues(mesurer(_page(decalage_x=-205)))
    assert any(a.startswith("encre au bord (gauche") for a in anomalies)


def test_format_et_resolution() -> None:
    anomalies = anomalies_absolues(mesurer(_page(taille=(900, 900))))
    assert "format différent de l'A4" in anomalies and "résolution faible" in anomalies


def test_flou_atypique_dans_le_lot() -> None:
    lignes: list[dict[str, Any]] = [
        {"type_pdf": "scan", "nettete": 400.0 + k, "contraste": 30.0, "luminosite": 230.0, "part_encre": 0.02, "anomalies": []}
        for k in range(20)
    ]
    lignes[3]["nettete"] = 20.0
    lignes[5]["nettete"] = 5000.0  # très net : non signalé
    anomalies_du_lot(lignes)
    assert lignes[3]["anomalies"] and lignes[3]["anomalies"][0].startswith("nettete atypique, faible")
    assert lignes[5]["anomalies"] == []
    assert sum(bool(ligne["anomalies"]) for ligne in lignes) == 1


def test_audit_d_un_petit_lot(tmp_path) -> None:
    documents = []
    for k, page in enumerate([_page(), _page(texte=False), _page(decalage_x=-205)]):
        chemin = tmp_path / f"MNM-00000{k + 1}_p1.png"
        Image.fromarray(page).save(chemin)
        documents.append({"doc_id": f"MNM-00000{k + 1}", "type_pdf": "numerique", "label": "memoire", "pages": [{"image": chemin.name}]})
    lignes = auditer(documents, tmp_path)
    assert [bool(ligne["anomalies"]) for ligne in lignes] == [False, True, True]
