"""Garde-fous de l'ouverture du test scellé, vérifiés sur une racine de données temporaire."""

from datetime import date
from pathlib import Path

import pytest

from commun.config import Configuration, charger_configuration
from commun.contrats import CLASSES_ZONES
from commun.fichiers_json import ecrire_json
from integration_recette.boucle_controlee.gerer_registre import promouvoir_initiale
from integration_recette.boucle_controlee.registre import enregistrer_candidat
from integration_recette.evaluer_test_scelle import evaluer, verifier_garde_fous


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Configuration:
    monkeypatch.setenv("MNEMIA_AXE1_DONNEES", str(tmp_path))
    return charger_configuration()


def test_refus_avant_la_date_d_ouverture(config: Configuration) -> None:
    with pytest.raises(PermissionError, match="avant"):
        verifier_garde_fous(config, "Responsable", date(2026, 12, 19), "v0.5.0")


def test_refus_sans_nom_du_responsable(config: Configuration) -> None:
    with pytest.raises(PermissionError, match="responsable"):
        verifier_garde_fous(config, " ", date(2026, 12, 20), "v0.5.0")


def test_refus_d_une_version_non_active(config: Configuration) -> None:
    registre = config.chemin_boucle("registre")
    enregistrer_candidat(registre, "v0.5.0", {}, {})
    with pytest.raises(PermissionError, match="version active"):
        verifier_garde_fous(config, "Responsable", date(2026, 12, 20), "v0.5.0")


def test_refus_d_une_seconde_ouverture(config: Configuration) -> None:
    registre = config.chemin_boucle("registre")
    enregistrer_candidat(registre, "v0.5.0", {}, {})
    promouvoir_initiale(registre, "v0.5.0", "Responsable")
    journal = config.chemin("scelle") / "journal_ouverture.json"
    journal.parent.mkdir(parents=True)
    journal.write_text("{}", encoding="utf-8")
    with pytest.raises(PermissionError, match="déjà été ouvert"):
        verifier_garde_fous(config, "Responsable", date(2026, 12, 20), "v0.5.0")


def _dossier_evaluation(tmp_path: Path) -> tuple[Path, Path]:
    """Deux mémoires et un autre document ; le second mémoire est illisible, donc absent des sorties."""
    sortie, extrait = tmp_path / "sorties", tmp_path / "test"
    champs = {"theme": "Étude", "auteurs": ["EXEMPLE Alpha"], "encadrants": ["GAMMA Delta"], "annee": "2024", "resume": "Texte."}
    boites = [{"classe": c, "x0": 10, "y0": 10 + 50 * i, "x1": 90, "y1": 40 + 50 * i} for i, c in enumerate(CLASSES_ZONES)]
    ids = ["MNM-350001", "MNM-350002", "MNM-350003"]
    labels = ["memoire", "memoire", "autre"]
    ecrire_json(
        extrait / "manifest" / "documents.json",
        {"documents": [{"doc_id": i, "label": e, "type_pdf": "numerique"} for i, e in zip(ids, labels, strict=True)]},
    )
    ecrire_json(
        extrait / "manifest" / "annotations.json",
        {"annotations": [{"doc_id": i, "largeur": 100, "hauteur": 300, "boites": boites, "champs": champs} for i in ids[:2]]},
    )
    detection = {"boites": [{**b, "confiance": 1.0} for b in boites]}
    ecrire_json(
        sortie / "predictions.json",
        {
            "documents": [
                {"doc_id": ids[0], "classification": {"label_predit": "memoire"}, "detection": detection},
                {"doc_id": ids[2], "classification": {"label_predit": "autre"}},
            ]
        },
    )
    ecrire_json(sortie / "extraction.json", {"documents": [{"doc_id": ids[0], "champs": {c: {"valeur": x} for c, x in champs.items()}}]})
    ecrire_json(sortie / "temps.json", [{"temps_cpu_s": 1.0, "nb_pages": 2}, {"temps_cpu_s": 3.0, "nb_pages": 2}])
    return sortie, extrait


def test_un_document_illisible_ne_perd_pas_l_ouverture(tmp_path: Path) -> None:
    resultats = evaluer(*_dossier_evaluation(tmp_path))
    assert resultats["n_non_traites"] == 1 and resultats["O1_classification"]["rappel"] == 0.5
    # Les cinq champs du mémoire illisible comptent comme faux, et ses quatre zones comme manquées.
    assert resultats["O3_extraction"]["exactitude"] == 0.5 and resultats["O3_extraction"]["n_champs"] == 10
    assert resultats["O2_detection"]["map50"] == pytest.approx(0.5, abs=0.01)
    bas, haut = resultats["O3_extraction"]["ic95_bootstrap_documents"]
    assert bas <= 0.5 <= haut
    assert resultats["O5_temps"]["moyenne_s_par_page"] == 1.0
