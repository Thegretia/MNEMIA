"""Export documents.json depuis le manifeste fusionné (sous-axe 1.1, tâche J1 de BEBEY DOUALA Loic)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from sous_axe_1_1_corpus.manifeste.construire_documents_json import construire_json

COLONNES = ["document_id", "nom_fichier", "chemin_relatif", "source_kind", "document_type", "split", "type_document"]


def manifeste(chemin: Path, lignes: list[list[str]]) -> Path:
    with open(chemin, "w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.writer(flux)
        ecrivain.writerow(COLONNES)
        ecrivain.writerows(lignes)
    return chemin


def test_identifiant_du_manifeste_et_support(tmp_path: Path) -> None:
    entree = manifeste(
        tmp_path / "m.csv",
        [
            ["DOC-0000000000000001", "Mémoire DUPONT Jean.pdf", "a\\Mémoire DUPONT Jean.pdf", "synthetic", "memoire", "train", "scanne"],
            ["DOC-0000000000000002", "b.pdf", "b.pdf", "synthetic", "autre", "validation", "numerique"],
            ["DOC-0000000000000003", "c.jpg", "c.jpg", "synthetic", "autre", "test", ""],
            ["DOC-0000000000000001", "copie.pdf", "copie.pdf", "synthetic", "memoire", "train", "scanne"],
        ],
    )
    documents = construire_json(entree, tmp_path / "documents.json")
    assert [d["doc_id"] for d in documents] == ["DOC-0000000000000001", "DOC-0000000000000002", "DOC-0000000000000003"]
    assert "DUPONT" not in json.dumps([d["doc_id"] for d in documents]), "aucun nom de personne dans l'identifiant"
    assert [d["support"] for d in documents] == ["pdf_scanne", "pdf_numerique", "photo"]
    assert documents[0]["chemin"] == "a/Mémoire DUPONT Jean.pdf"
    assert [d["split"] for d in documents] == ["train", "val", "test"]
    assert json.loads((tmp_path / "documents.json").read_text(encoding="utf-8")) == documents


@pytest.mark.parametrize(
    ("ligne", "message"),
    [
        (["DOC-0000000000000001", "a.pdf", "a.pdf", "synthetic", "incertain", "train", ""], "Type de document invalide"),
        (["DOC-0000000000000001", "a.pdf", "a.pdf", "synthetic", "memoire", "", ""], "Split invalide"),
        (["", "a.pdf", "a.pdf", "synthetic", "memoire", "train", ""], "document_id vide"),
        (["DOC-0000000000000001", "a.docx", "a.docx", "synthetic", "memoire", "train", ""], "Extension non supportée"),
    ],
)
def test_lignes_refusees(tmp_path: Path, ligne: list[str], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        construire_json(manifeste(tmp_path / "m.csv", [ligne]), tmp_path / "d.json")


def test_copies_dans_deux_splits_refusees(tmp_path: Path) -> None:
    entree = manifeste(
        tmp_path / "m.csv",
        [
            ["DOC-0000000000000001", "a.pdf", "a.pdf", "synthetic", "memoire", "train", ""],
            ["DOC-0000000000000001", "b.pdf", "b.pdf", "synthetic", "memoire", "test", ""],
        ],
    )
    with pytest.raises(ValueError, match="fuite"):
        construire_json(entree, tmp_path / "d.json")
