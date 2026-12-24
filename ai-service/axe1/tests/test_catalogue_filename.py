"""Colonne filename de catalogue.csv : nom du fichier traité, tel que déposé (D24)."""

import csv
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image

from commun.config import charger_configuration
from commun.contrats import COLONNES_CATALOGUE
from commun.corpus import RegistreIdentifiants
from integration_recette import pipeline
from sous_axe_1_4_extraction import export_catalogue as ec


def _resultat(doc_id: str, label: str = "memoire") -> dict[str, Any]:
    vide = {"valeur": "", "brut": "", "confiance": None}
    personnes: dict[str, Any] = {"valeur": [], "brut": "", "confiance": None}
    champs = {"theme": vide, "auteurs": personnes, "encadrants": personnes, "annee": vide, "resume": vide}
    classification = {"label_predit": label, "score_fusion": 0.9, "seuil": 0.5, "modalites": ["texte"]}
    return {
        "prediction": {"doc_id": doc_id, "classification": classification},
        "extraction": {"doc_id": doc_id, "source": "natif", "champs": champs} if label == "memoire" else None,
        "temps_cpu_s": 0.1,
        "etapes_cpu_s": {},
        "nb_pages": 1,
        "type_pdf": "numerique",
    }


def _executer(chemins: list[Path], sortie: Path, monkeypatch: pytest.MonkeyPatch, autres: tuple[str, ...] = ()) -> list[dict[str, str]]:
    recus: list[Path] = []

    def traiter(doc_id: str, pdf: Path, *_: Any) -> dict[str, Any]:
        recus.append(pdf)
        return _resultat(doc_id, "autre" if doc_id in autres else "memoire")

    monkeypatch.setattr(pipeline, "charger_version", lambda *_: SimpleNamespace(version="v1.0.0"))
    monkeypatch.setattr(pipeline, "traiter_document", traiter)
    monkeypatch.setattr(pipeline, "ecrire_json", lambda *_, **__: None)
    pipeline.executer(
        chemins, sortie, charger_configuration(), alimenter_file=False, registre=RegistreIdentifiants(sortie.parent / "registre.json")
    )
    assert all(p.suffix.lower() == ".pdf" for p in recus)
    with (sortie / "catalogue.csv").open(encoding="utf-8", newline="") as flux:
        return list(csv.DictReader(flux))


def test_position_de_la_colonne() -> None:
    assert COLONNES_CATALOGUE[:2] == ["doc_id", "filename"]


def test_nom_du_fichier_depose(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    noms = ["MNM-000001.pdf", 'Mémoire été, version "finale" (2).pdf', "MNM-000003.pdf"]
    for i, nom in enumerate(noms):
        (tmp_path / nom).write_bytes(f"%PDF-{i}".encode())
    lignes = _executer([tmp_path / n for n in noms], tmp_path / "sorties", monkeypatch, autres=("MNM-000003",))
    # Un document classé « autre » n'entre pas au catalogue ; les autres gardent leur nom, sans le dossier.
    assert {ligne["filename"] for ligne in lignes} == set(noms[:2])
    assert next(ligne["doc_id"] for ligne in lignes if ligne["filename"] == noms[0]) == "MNM-000001"


def test_photo_garde_son_nom_et_non_celui_du_pdf_temporaire(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    photo = tmp_path / "IMG_2041.JPG"
    Image.new("RGB", (60, 80), "white").save(photo)
    assert [ligne["filename"] for ligne in _executer([photo], tmp_path / "sorties", monkeypatch)] == ["IMG_2041.JPG"]


@pytest.mark.skipif(os.name != "posix", reason="noms de fichiers en octets")
def test_nom_non_utf8_reste_ecrivable() -> None:
    nom = pipeline.nom_affichable(Path(os.fsdecode(b"m\xe9moire.pdf")))
    assert nom.encode("utf-8") and nom.endswith("moire.pdf")


@pytest.mark.parametrize("fichier", ["pdf/memoire 1.pdf", "C:\\depot\\memoire 1.pdf", "memoire 1.pdf"])
def test_export_garde_le_nom_sans_dossier(fichier: str) -> None:
    contrat = {"colonnes": ["doc_id", "filename"], "separateur": ",", "separateur_personnes": " ; "}
    lignes, _ = ec.construire_lignes([{"doc_id": "MNM-000001"}], {"MNM-000001": {"fichier": fichier}}, contrat)
    assert lignes == [["MNM-000001", "memoire 1.pdf"]]
    assert ec.construire_lignes([{"doc_id": "MNM-000001"}], {}, contrat)[0] == [["MNM-000001", ""]]
