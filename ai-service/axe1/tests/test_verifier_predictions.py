"""Validation de predictions.json pour la classification (livrable J2 de BEBEY)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from sous_axe_1_2_classification.verifier_predictions import main

FIXTURE = Path(__file__).parent / "fixtures" / "predictions" / "predictions_valide.json"


def _ecrire(dossier: Path, contenu: dict, nom: str = "predictions.json") -> Path:
    chemin = dossier / nom
    chemin.write_text(json.dumps(contenu, ensure_ascii=False), encoding="utf-8")
    return chemin


def _documents(dossier: Path, ids: list[str]) -> Path:
    return _ecrire(dossier, {"documents": [{"doc_id": i, "split": "validation"} for i in ids]}, "documents.json")


def _rapport(dossier: Path, *arguments: str) -> tuple[int, dict]:
    sortie = dossier / "rapport.json"
    code = main([*arguments, "--rapport-json", str(sortie)])
    return code, json.loads(sortie.read_text(encoding="utf-8"))


def test_fixture_valide(tmp_path: Path) -> None:
    documents = _documents(tmp_path, ["MNM-000001", "MNM-000002", "MNM-000003"])
    code, rapport = _rapport(tmp_path, "--predictions", str(FIXTURE), "--documents", str(documents))
    assert code == 0 and rapport["ok"] and rapport["erreurs"] == []


@pytest.mark.parametrize(
    ("modifier", "attendu"),
    [
        (lambda d: d["documents"][0]["classification"].update(score_fusion=1.3), "hors de [0, 1]"),
        (lambda d: d["documents"][0].pop("classification"), "classification"),
        (lambda d: d["documents"][0].update(detection={}), "detection"),
    ],
)
def test_erreurs_detectees(tmp_path: Path, modifier, attendu: str) -> None:
    contenu = copy.deepcopy(json.loads(FIXTURE.read_text(encoding="utf-8")))
    modifier(contenu)
    code, rapport = _rapport(tmp_path, "--predictions", str(_ecrire(tmp_path, contenu)), "--documents", str(_documents(tmp_path, [])))
    assert code == 1
    assert any(attendu in e for e in rapport["erreurs"])


def test_label_incoherent_avec_le_seuil_signale(tmp_path: Path) -> None:
    contenu = json.loads(FIXTURE.read_text(encoding="utf-8"))
    contenu["documents"][0]["classification"]["label_predit"] = "autre"  # score_fusion 0.9 >= 0.5
    documents = _documents(tmp_path, ["MNM-000001", "MNM-000002", "MNM-000003"])
    code, rapport = _rapport(tmp_path, "--predictions", str(_ecrire(tmp_path, contenu)), "--documents", str(documents))
    assert code == 0  # avertissement, pas erreur : le schéma ne fixe pas la convention « >= seuil »
    assert any("label_predit" in a for a in rapport["avertissements"])


def test_doublon_et_orpheline(tmp_path: Path) -> None:
    contenu = json.loads(FIXTURE.read_text(encoding="utf-8"))
    contenu["documents"].append(copy.deepcopy(contenu["documents"][0]))
    documents = _documents(tmp_path, ["MNM-000001", "MNM-000002"])  # MNM-000003 absent : orpheline
    code, rapport = _rapport(tmp_path, "--predictions", str(_ecrire(tmp_path, contenu)), "--documents", str(documents))
    texte = " ".join(rapport["erreurs"] + rapport["avertissements"])
    assert code == 1
    assert "MNM-000001" in texte and "MNM-000003" in texte
