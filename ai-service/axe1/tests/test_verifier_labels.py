"""Audit de cohérence des labels (sous-axe 1.1, tâche J1 d'EVENGUE Philomène)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from sous_axe_1_1_corpus.controles.verifier_labels import boite_normalisee, convertir_contrats, verifier_depuis_contrats

CLASSES = ["THEME", "AUTEURS", "ENCADRANTS", "ANNEE"]


def corpus() -> tuple[dict, dict, dict]:
    documents, annotations = [], []
    for i in range(8):
        doc_id, label = f"MNM-{i:06d}", "memoire" if i % 2 == 0 else "autre"
        documents.append({"doc_id": doc_id, "label": label, "type_pdf": "scan" if i % 3 == 0 else "numerique", "groupe": f"G{i}"})
        boites = [{"classe": c, "x0": 100, "y0": 100 + 200 * k, "x1": 1100, "y1": 180 + 200 * k} for k, c in enumerate(CLASSES)]
        champs = {"theme": "Sujet", "auteurs": ["A"], "encadrants": ["B"], "annee": "2024", "resume": ""}
        annotations.append(
            {
                "doc_id": doc_id,
                "label": label,
                "page": 1,
                "largeur": 1240,
                "hauteur": 1754,
                "boites": boites if label == "memoire" else [],
                "champs": champs,
            }
        )
    decoupage = {"entrainement": [d["doc_id"] for d in documents[:6]], "validation": [d["doc_id"] for d in documents[6:]]}
    return {"synthetique": True, "documents": documents}, {"annotations": annotations}, decoupage


def ecrire(dossier: Path, documents: dict, annotations: dict, decoupage: dict) -> tuple[Path, Path, Path]:
    chemins = (dossier / "documents.json", dossier / "annotations.json", dossier / "decoupage.json")
    for chemin, contenu in zip(chemins, (documents, annotations, decoupage), strict=True):
        chemin.write_text(json.dumps(contenu), encoding="utf-8")
    return chemins


def test_boite_normalisee() -> None:
    assert boite_normalisee({"x0": 0, "y0": 0, "x1": 1240, "y1": 877}, 1240, 1754) == [0.5, 0.25, 1.0, 0.5]


def test_conversion() -> None:
    manifeste, annotations, splits = convertir_contrats(*corpus())
    assert manifeste[0] == {
        "document_id": "MNM-000000",
        "label": "memoire",
        "pdf_type": "scan",
        "group_id": "G0",
        "source_kind": "synthetic",
    }
    assert [z["label"] for z in annotations[0]["zones"]] == ["theme", "auteurs", "encadrants", "annee"]
    assert set(splits) == {"train", "validation"}


def test_corpus_coherent(tmp_path: Path) -> None:
    rapport = verifier_depuis_contrats(*ecrire(tmp_path, *corpus()), tmp_path / "rapport")
    assert rapport["status"] == "VALIDE" and rapport["summary"]["errors_count"] == 0
    assert rapport["class_distribution"]["counts"] == {"autre": 4, "memoire": 4}
    assert (tmp_path / "rapport" / "rapport_coherence_labels.txt").exists()


@pytest.mark.parametrize("defaut", ["zone_manquante", "fuite", "classe"])
def test_defauts_detectes(tmp_path: Path, defaut: str) -> None:
    documents, annotations, decoupage = copy.deepcopy(corpus())
    if defaut == "zone_manquante":
        annotations["annotations"][0]["boites"].pop()
    elif defaut == "fuite":
        decoupage["validation"].append("MNM-000000")
    else:
        annotations["annotations"][1]["label"] = "rapport"
        documents["documents"][1]["label"] = "rapport"
    rapport = verifier_depuis_contrats(*ecrire(tmp_path, documents, annotations, decoupage), tmp_path / "rapport")
    assert rapport["status"] == "INCOHERENT"
