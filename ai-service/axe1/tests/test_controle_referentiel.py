"""Référentiel des labels et transcriptions (tâches de TSAGUE Nydhelle) : contrôles, gel, export vers l'évaluation."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from donnees_reelles import controle_referentiel as cr
from donnees_reelles.evaluation import lire_annotations, valeur_annotee

MODELE = cr.RACINE_AXE1 / "sous_axe_1_1_corpus" / "annotation" / "modeles" / "referentiel_modele.csv"


def _ligne(**valeurs: str) -> cr.Ligne:
    base = {**cr.lire_csv(MODELE)[0], "document_id": "MNM-400001", "source_kind": "real"}
    return {**base, **valeurs}


def test_modele_fourni_conforme() -> None:
    erreurs, avertissements, stats = cr.controler(cr.lire_csv(MODELE))
    assert erreurs == [] and avertissements == [] and stats["documents"] == 2


@pytest.mark.parametrize(
    ("changement", "motif"),
    [
        ({"document_id": "DOC-0123456789abcdef"}, "hors nomenclature"),
        ({"document_id": "MNM-000012"}, "hors de la plage"),
        ({"annee": "2025/2026"}, "AAAA"),
        ({"annee": "2019-2020"}, "ne contient pas"),
        ({"zones_presentes": "theme|auteurs|annee"}, "encadrants absente"),
        ({"theme": ""}, "vide"),
        ({"statut_verification": "ambigu"}, "sans description"),
        ({"verifie_par": ""}, "sans verifie_par"),
        ({"document_type": "autre"}, "n'a pas de zones"),
    ],
)
def test_erreurs_detectees(changement: dict[str, str], motif: str) -> None:
    erreurs, _, _ = cr.controler([_ligne(**changement)])
    assert any(motif in e for e in erreurs), erreurs


def test_doublon_lot_scelle_et_labels(tmp_path: Path) -> None:
    (tmp_path / "MNM-400001.txt").write_text("0 0.5 0.5 0.1 0.1\n", encoding="utf-8")
    erreurs, _, _ = cr.controler([_ligne(), _ligne()], exclus={"MNM-400001"}, labels=tmp_path, connus=set())
    for motif in ("en double", "lot scellé", "label YOLO", "manifeste"):
        assert any(motif in e for e in erreurs), motif


def test_gel_unique_et_resume_sans_nom(tmp_path: Path) -> None:
    source = tmp_path / "r.csv"
    source.write_bytes(MODELE.read_bytes())
    prive = tmp_path / "prive"
    assert cr.main(["figer", "--csv", str(source), "--version", "v1", "--prive", str(prive)]) == 0
    assert "NOM" not in (prive / "referentiel_v1_resume.md").read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        cr.main(["figer", "--csv", str(source), "--version", "v1", "--prive", str(prive)])


def test_export_lu_par_l_evaluation(tmp_path: Path) -> None:
    with (tmp_path / "manifeste_prive.csv").open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.writer(flux)
        ecrivain.writerow(["doc_id", "fichier", "partie", "representant"])
        ecrivain.writerow(["MNM-400001", "a.pdf", "developpement", "oui"])
    assert cr.exporter_annotation([_ligne(), _ligne(document_id="MNM-400002")], tmp_path) == 1
    (annotation,) = lire_annotations(tmp_path / "annotation_a_remplir.csv", "developpement")
    assert valeur_annotee("encadrants", annotation["encadrants"]) == ["Pr EXEMPLE Alpha", "Dr EXEMPLE Bêta"]
