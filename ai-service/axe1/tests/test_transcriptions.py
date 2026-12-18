"""Schéma des transcriptions et textes synthétiques liés aux doc_id (sous-axe 1.1, tâche J1 de KPOUMIE Amza)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from commun.contrats import ErreurContrat, exporter_schemas, valider
from sous_axe_1_1_corpus.transcriptions import generer, verifier

IDS = [f"MNM-{i:06d}" for i in range(1, 21)]


@pytest.fixture(scope="module")
def donnees() -> dict:
    documents = [(d, "memoire" if i % 2 else "autre") for i, d in enumerate(IDS)]
    return generer(documents, "test", 7)


def test_schema_et_liaison(donnees: dict) -> None:
    valider(donnees, "transcriptions")
    assert [t["doc_id"] for t in donnees["transcriptions"]] == IDS
    assert verifier(donnees, set(IDS)) == []


def test_deterministe_et_independant_de_l_ordre() -> None:
    a = generer([(d, "memoire") for d in IDS], "test", 7)
    b = generer([(d, "memoire") for d in reversed(IDS)], "test", 7)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    c = generer([(d, "memoire") for d in IDS], "test", 8)
    assert c["transcriptions"][0]["sha256_texte"] != a["transcriptions"][0]["sha256_texte"]


def test_verifier_detecte_les_defauts(donnees: dict) -> None:
    abime = copy.deepcopy(donnees)
    abime["transcriptions"][0]["pages"][0]["texte"] += " ajout"
    abime["transcriptions"][1]["champs"]["theme"] = "Titre qui n'est pas sur la couverture"
    abime["transcriptions"].append(copy.deepcopy(abime["transcriptions"][2]))
    erreurs = verifier(abime, set(IDS) | {"MNM-999999"})
    assert any("sha256_texte" in e for e in erreurs)
    assert any("absent de la couverture" in e for e in erreurs)
    assert any("en double" in e for e in erreurs)
    assert any("MNM-999999 : document sans transcription" in e for e in erreurs)


def test_contrat_refuse_le_reel_et_les_identifiants_inconnus(donnees: dict) -> None:
    reel = copy.deepcopy(donnees)
    reel["synthetique"] = False
    with pytest.raises(ErreurContrat):
        valider(reel, "transcriptions")
    mauvais = copy.deepcopy(donnees)
    mauvais["transcriptions"][0]["doc_id"] = "DOC-0123456789abcdef"
    assert verifier(mauvais) and verifier(mauvais)[0].startswith("transcriptions.json non conforme")


def test_schema_exporte_a_jour(tmp_path: Path) -> None:
    exporter_schemas(tmp_path)
    publie = Path(__file__).resolve().parents[1] / "contrats" / "transcriptions.schema.json"
    assert (tmp_path / "transcriptions.schema.json").read_text(encoding="utf-8") == publie.read_text(encoding="utf-8")
