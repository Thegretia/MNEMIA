"""Tâches J2 à J5 d'EVENGUE Philomène normalisées sur les entrées et sorties de la chaîne.

J2 fusion et seuil sur la validation, J3 grille par classe de la détection, J4 rapport O3, J5 recette O1 de la
fusion figée. Données synthétiques seulement ; aucun test n'ouvre d'archive scellée.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from commun.config import Configuration
from integration_recette.evaluer_test_scelle import conserver_sorties
from integration_recette.recette_o1_test_scelle import evaluer_recette_o1_test_scelle, resume_public
from sous_axe_1_2_classification.pilotage_fusion_validation import piloter_sur_validation
from sous_axe_1_3_detection.evaluation_zones_yolo import BoxRecord, boites_chaine, build_evaluation_grid, lire_predictions_chaine
from sous_axe_1_4_extraction.rapport_exactitude_o3 import _extract_records_map, classify_field_error, compute_o3_accuracy_report

IDS = [f"MNM-{i:06d}" for i in range(1, 41)]
Y = np.array([i % 2 for i in range(40)])
BOITES = [
    {"classe": "THEME", "x0": 100, "y0": 200, "x1": 900, "y1": 300},
    {"classe": "AUTEURS", "x0": 100, "y0": 400, "x1": 900, "y1": 480},
    {"classe": "ENCADRANTS", "x0": 100, "y0": 600, "x1": 900, "y1": 680},
    {"classe": "ANNEE", "x0": 600, "y0": 1200, "x1": 800, "y1": 1260},
]


def _scores(graine: int, bruit: float) -> np.ndarray:
    rng = np.random.default_rng(graine)
    return np.clip(0.2 + 0.6 * Y + rng.normal(0, bruit, len(Y)), 0.0, 1.0)


def _figer(dossier: Path) -> Path:
    piloter_sur_validation(IDS, _scores(1, 0.25), _scores(2, 0.1), Y, min_recall=0.9, output_dir=dossier)
    return dossier / "fusion_seuil_config.json"


# J2


def test_fusion_figee_verrouillee_et_non_ecrasable(tmp_path: Path) -> None:
    chemin = _figer(tmp_path)
    figee = json.loads(chemin.read_text(encoding="utf-8"))
    assert figee["locked"] is True and len(figee["config_sha256"]) == 64
    assert figee["validation_split"] == "validation"
    with pytest.raises(FileExistsError):
        _figer(tmp_path)


def test_rapport_de_validation_respecte_le_rappel_de_reglage(tmp_path: Path) -> None:
    rapport = piloter_sur_validation(IDS, _scores(1, 0.25), _scores(2, 0.1), Y, min_recall=0.9, output_dir=tmp_path)
    assert rapport["comparison"]["fused_calibrated_at_selected_threshold"]["recall"] >= 0.9
    texte = (tmp_path / "justification_seuil.txt").read_text(encoding="utf-8")
    assert str(tmp_path) not in texte  # aucun chemin machine dans les sorties publiées


# J3


def test_boites_du_contrat_normalisees_par_la_page() -> None:
    (boite,) = boites_chaine([BOITES[0] | {"confiance": 0.7}], "MNM-000001", 1000, 1400, verite=False)
    assert boite.class_id == 0 and boite.confidence == pytest.approx(0.7)
    assert boite.bbox_xyxy == pytest.approx((0.1, 200 / 1400, 0.9, 300 / 1400))
    (verite,) = boites_chaine([BOITES[3] | {"confiance": 0.1}], "MNM-000001", 1000, 1400, verite=True)
    assert verite.class_id == 3 and verite.confidence == 1.0


def test_predictions_au_contrat_ou_par_document(tmp_path: Path) -> None:
    contrat = tmp_path / "predictions.json"
    contrat.write_text(json.dumps({"documents": [{"doc_id": "MNM-000001", "detection": {"boites": BOITES}}]}), encoding="utf-8")
    par_document = tmp_path / "predictions_validation_x.json"
    par_document.write_text(json.dumps({"MNM-000001": BOITES}), encoding="utf-8")
    assert lire_predictions_chaine(contrat) == lire_predictions_chaine(par_document) == {"MNM-000001": BOITES}


def test_grille_parfaite_puis_classe_manquee(tmp_path: Path) -> None:
    verite: list[BoxRecord] = []
    for doc_id in IDS[:10]:
        verite += boites_chaine(BOITES, doc_id, 1000, 1400, verite=True)
    resume = build_evaluation_grid(list(verite), verite, output_dir=tmp_path / "a")
    assert resume["mAP_0_5_global"] == pytest.approx(1.0) and resume["target_reached"]
    sans_annee = [b for b in verite if b.class_id != 3]
    resume = build_evaluation_grid(sans_annee, verite, output_dir=tmp_path / "b")
    assert resume["ap_0_5_par_classe"]["ANNEE"] == pytest.approx(0.0)
    assert "MNM-" not in (tmp_path / "b" / "grille_metriques_par_classe.csv").read_text(encoding="utf-8")


# J4


def test_extraction_au_contrat_lue_par_valeur() -> None:
    extraction = {"documents": [{"doc_id": "MNM-000001", "champs": {"theme": {"valeur": "Titre", "brut": "x", "confiance": 0.9}}}]}
    annotations = {"annotations": [{"doc_id": "MNM-000001", "champs": {"theme": "Titre", "auteurs": ["A"]}}]}
    assert _extract_records_map(extraction, "p")["MNM-000001"]["theme"] == "Titre"
    assert _extract_records_map(annotations, "v")["MNM-000001"]["auteurs"] == ["A"]


def test_egalite_exacte_comme_la_chaine() -> None:
    decompose, compose = "Me\u0301moire", "M\u00e9moire"
    assert classify_field_error("theme", decompose, compose)[0]  # NFC, comme champ_exact
    assert classify_field_error("theme", "memoire", "Mémoire")[1] == "FORMAT_OU_CASSE"  # casse conservée
    assert not classify_field_error("auteurs", ["B", "A"], ["A", "B"])[0]  # listes dans l'ordre


def test_rapport_o3_sur_le_format_de_la_chaine(tmp_path: Path) -> None:
    def champs(theme: str) -> dict[str, object]:
        return {"theme": theme, "auteurs": ["A. B"], "encadrants": ["C. D"], "annee": "2026", "resume": "R"}

    extraction = {
        "documents": [
            {"doc_id": i, "champs": {k: {"valeur": v} for k, v in champs("T" if n else "faux").items()}} for n, i in enumerate(IDS[:4])
        ]
    }
    (tmp_path / "e.json").write_text(json.dumps(extraction), encoding="utf-8")
    (tmp_path / "v.json").write_text(json.dumps({i: champs("T") for i in IDS[:4]}), encoding="utf-8")
    rapport = compute_o3_accuracy_report(tmp_path / "e.json", tmp_path / "v.json", tmp_path / "sortie")
    assert rapport["overall"]["fields_evaluated"] == 20 and rapport["overall"]["exact_matches"] == 19


# J5


def _predictions_test(dossier: Path) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    s_cnn, s_gru = _scores(3, 0.25), _scores(4, 0.1)
    documents = [
        {"doc_id": i, "classification": {"score_cnn": float(a), "score_texte": float(b)}} for i, a, b in zip(IDS, s_cnn, s_gru, strict=True)
    ]
    (dossier / "predictions.json").write_text(json.dumps({"documents": documents}), encoding="utf-8")
    labels = [{"doc_id": i, "label": "memoire" if y else "autre"} for i, y in zip(IDS, Y, strict=True)]
    (dossier / "documents.json").write_text(json.dumps({"documents": labels}), encoding="utf-8")


def test_recette_refusee_sans_autorisation(tmp_path: Path) -> None:
    config = _figer(tmp_path / "figee")
    _predictions_test(tmp_path / "eval")
    p = tmp_path / "eval"
    with pytest.raises(PermissionError):
        evaluer_recette_o1_test_scelle(config, p / "predictions.json", p / "predictions.json", p / "documents.json")
    with pytest.raises(ValueError):
        evaluer_recette_o1_test_scelle(
            config, p / "predictions.json", p / "predictions.json", p / "documents.json", autorisation_ouverture_test=True
        )


def test_recette_sur_predictions_au_contrat_et_resume_sans_identifiant(tmp_path: Path) -> None:
    config = _figer(tmp_path / "figee")
    p = tmp_path / "eval"
    _predictions_test(p)
    rapport = evaluer_recette_o1_test_scelle(
        config,
        p / "predictions.json",
        p / "predictions.json",
        p / "documents.json",
        output_dir=p / "recette_o1",
        autorisation_ouverture_test=True,
        autorise_par="Responsable",
    )
    assert rapport["alignement"]["n_documents_gt"] == 40 and not rapport["alignement"]["missing_cnn"]
    assert rapport["metriques"]["recall_o1"] >= 0.85
    assert "MNM-" not in json.dumps(resume_public(rapport))
    assert (p / "recette_o1" / "predictions_test_scelle.csv").is_file()


def test_configuration_figee_alteree_refusee(tmp_path: Path) -> None:
    config = _figer(tmp_path / "figee")
    contenu = json.loads(config.read_text(encoding="utf-8"))
    contenu["threshold"] = 0.1
    config.write_text(json.dumps(contenu), encoding="utf-8")
    p = tmp_path / "eval"
    _predictions_test(p)
    with pytest.raises(ValueError, match="Intégrité"):
        evaluer_recette_o1_test_scelle(
            config, p / "predictions.json", p / "predictions.json", p / "documents.json", autorisation_ouverture_test=True, autorise_par="R"
        )


def test_sorties_du_test_conservees_dans_le_dossier_prive(tmp_path: Path) -> None:
    config = Configuration(brute={"chemins": {"scelle": "scelle"}}, racine_donnees=tmp_path)
    sortie, extrait = tmp_path / "sorties", tmp_path / "test"
    _predictions_test(sortie)
    (extrait / "manifest").mkdir(parents=True)
    (extrait / "manifest" / "documents.json").write_text("{}", encoding="utf-8")
    dossier = conserver_sorties(config, sortie, extrait, "v0.5.0")
    assert dossier == tmp_path / "scelle" / "evaluation_v0.5.0"
    assert {f.name for f in dossier.iterdir()} == {"predictions.json", "documents.json"}
