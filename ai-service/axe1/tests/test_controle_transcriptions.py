"""Contrôle qualité des transcriptions d'entrée de la branche texte (tâche J2 de KONO)."""

from __future__ import annotations

import json
from pathlib import Path

from sous_axe_1_2_classification.controle_transcriptions import controler, echantillon, verite_document

VERITE = "Université de Démonstration\nMémoire de fin d'études\nPrésenté par : Awa NGO\nEncadreur : Dr MBARGA\nAnnée académique 2024-2025"


def test_texte_identique_conforme() -> None:
    ligne = controler(VERITE, VERITE)
    assert ligne["verdict"] == "conforme" and ligne["cer"] == 0.0 and ligne["motifs"] == ""


def test_ordre_de_lecture_different_reste_conforme() -> None:
    blocs = VERITE.split("\n")
    ligne = controler(VERITE, "\n".join([blocs[3], blocs[4], blocs[0], blocs[1], blocs[2]]))
    assert ligne["verdict"] == "conforme" and ligne["mots_retrouves"] == 1.0
    assert "ordre de lecture" in ligne["motifs"]


def test_mot_discriminant_perdu() -> None:
    ligne = controler(VERITE, VERITE.replace("Mémoire", "M€moire"))
    assert ligne["verdict"] == "à revoir" and "mémoire" in ligne["mots_discriminants_perdus"].split()


def test_texte_vide_ou_tronque() -> None:
    assert "texte vide" in controler(VERITE, "")["motifs"]
    assert "texte tronqué" in controler(VERITE, VERITE[:40])["motifs"]


def test_lecture_de_la_verite(tmp_path: Path) -> None:
    chemin = tmp_path / "MNM-000001.json"
    pages = [{"page": 2, "texte": "deux"}, {"page": 1, "texte": "un"}, {"page": 3, "texte": "trois"}]
    chemin.write_text(json.dumps({"doc_id": "MNM-000001", "source": "verite_generateur", "pages": pages}), encoding="utf-8")
    assert verite_document(chemin, pages=2) == "un\ndeux"


def test_echantillon_stratifie_et_reproductible() -> None:
    lignes = [
        {"doc_id": f"MNM-{k:06d}", "type_pdf": ("scan", "numerique")[k % 2], "label": ("memoire", "autre")[(k // 2) % 2]} for k in range(40)
    ]
    a, b = echantillon(lignes, 3), echantillon(lignes, 3)
    assert [x["doc_id"] for x in a] == [x["doc_id"] for x in b]
    strates = {(x["type_pdf"], x["label"]) for x in a}
    assert len(a) == 12 and len(strates) == 4
