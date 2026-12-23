import json
from pathlib import Path

import pytest

from commun.contrats import ErreurContrat, exporter_schemas, valider


def _document() -> dict:
    return {
        "version_contrat": "1.0",
        "corpus": "test",
        "synthetique": True,
        "documents": [
            {
                "doc_id": "MNM-000001",
                "fichier": "corpus/pdf/MNM-000001.pdf",
                "sha256": "0" * 64,
                "type_pdf": "scan",
                "label": "memoire",
                "sous_type": "memoire_master",
                "annee": 2020,
                "nb_pages": 1,
                "pages": [{"page": 1, "image": "p.png", "largeur": 10, "hauteur": 10, "sha256": "0" * 64}],
                "provenance": "synthétique",
            }
        ],
    }


def test_document_valide() -> None:
    valider(_document(), "documents")


def test_identifiant_invalide_refuse() -> None:
    donnees = _document()
    donnees["documents"][0]["doc_id"] = "X-1"
    with pytest.raises(ErreurContrat):
        valider(donnees, "documents")


def test_corpus_non_synthetique_refuse() -> None:
    donnees = _document()
    donnees["synthetique"] = False
    with pytest.raises(ErreurContrat):
        valider(donnees, "documents")


def test_predictions_valides() -> None:
    valider(
        {
            "version_contrat": "1.0",
            "modeles": {},
            "documents": [
                {
                    "doc_id": "MNM-000001",
                    "classification": {"score_fusion": 0.7, "seuil": 0.5, "label_predit": "memoire", "modalites": ["image"]},
                }
            ],
        },
        "predictions",
    )


def test_export_des_schemas(tmp_path: Path) -> None:
    fichiers = exporter_schemas(tmp_path)
    assert {f.name for f in fichiers} >= {"documents.schema.json", "catalogue.contrat.json"}
    assert json.loads((tmp_path / "extraction.schema.json").read_text(encoding="utf-8"))["title"] == "extraction.json"
