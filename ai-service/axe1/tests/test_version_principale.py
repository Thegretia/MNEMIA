"""Version principale v1.2.0, secours v1.0.0 et recette (D26)."""

import csv
from pathlib import Path
from typing import Any

import pytest

from commun.config import charger_configuration
from commun.fichiers_json import lire_json
from integration_recette import pipeline
from integration_recette.jeu_demonstration import generer
from integration_recette.rapport_v1 import _version
from sous_axe_1_3_detection.detecteurs import Ligne
from sous_axe_1_3_detection.regles_couverture_reelle import CLES_V2, DATE_STAGE_V2, zones_par_libelles
from sous_axe_1_4_extraction.normalisation_couverture import personnes_par_colonnes


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setenv("MNEMIA_AXE1_DONNEES", str(tmp_path / "donnees"))
    return charger_configuration()


@pytest.fixture
def pdf(tmp_path: Path, config: Any) -> Path:
    generer(tmp_path / "demo", 1)
    source = next((tmp_path / "demo").glob("*.pdf"))
    return source.rename(tmp_path / "Mon mémoire.pdf")


def _catalogue(sortie: Path) -> list[dict[str, str]]:
    with (sortie / "catalogue.csv").open(encoding="utf-8", newline="") as flux:
        return list(csv.DictReader(flux))


def test_versions_de_la_configuration(config: Any) -> None:
    assert pipeline.version_publiee_par_defaut(config) == "v1.2.0"
    assert pipeline.version_de_secours(config, "v1.2.0") == "v1.0.0"
    assert pipeline.version_de_secours(config, "v1.0.0") is None
    assert _version(config) == "v1.0.0"  # rapport et recette


def test_un_fichier_sans_option_donne_un_catalogue(pdf: Path, tmp_path: Path, config: Any) -> None:
    """Clone neuf, aucun poids privé, aucun registre : la commande sans option suffit."""
    pipeline.executer([pdf], tmp_path / "s", config)
    (ligne,) = _catalogue(tmp_path / "s")
    assert ligne["filename"] == "Mon mémoire.pdf" and ligne["doc_id"] == "MNM-400001" and ligne["theme"]
    assert lire_json(tmp_path / "s" / "predictions.json")["modeles"] == {"version": "v1.2.0"}


def _panne(monkeypatch: pytest.MonkeyPatch, versions: set[str]) -> None:
    traiter = pipeline.traiter_document

    def fragile(doc_id: str, chemin: Path, modeles: Any, *reste: Any) -> dict[str, Any]:
        if modeles.version in versions:
            raise RuntimeError("panne simulée")
        return traiter(doc_id, chemin, modeles, *reste)

    monkeypatch.setattr(pipeline, "traiter_document", fragile)


def test_secours_reprend_le_document(pdf: Path, tmp_path: Path, config: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _panne(monkeypatch, {"v1.2.0"})
    pipeline.executer([pdf], tmp_path / "s", config)
    assert len(_catalogue(tmp_path / "s")) == 1
    modeles = lire_json(tmp_path / "s" / "predictions.json")["modeles"]
    assert modeles == {"version": "v1.2.0", "secours": {"version": "v1.0.0", "doc_id": ["MNM-400001"]}}
    assert "version de secours v1.0.0" in config.chemin_boucle("file_verification").read_text(encoding="utf-8")


def test_pas_de_secours_quand_une_version_est_demandee(pdf: Path, tmp_path: Path, config: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _panne(monkeypatch, {"v1.2.0"})
    pipeline.executer([pdf], tmp_path / "s", config, "v1.2.0")
    assert _catalogue(tmp_path / "s") == []
    assert lire_json(tmp_path / "s" / "erreurs.json")["erreurs"][0]["erreur"] == "RuntimeError"


def test_echec_des_deux_versions_consigne(pdf: Path, tmp_path: Path, config: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _panne(monkeypatch, {"v1.2.0", "v1.0.0"})
    pipeline.executer([pdf], tmp_path / "s", config)
    assert _catalogue(tmp_path / "s") == [] and lire_json(tmp_path / "s" / "erreurs.json")["documents_en_erreur"] == 1


def test_libelle_qualifie_retire_et_zone_etendue() -> None:
    lignes = ["Encadreur industriel : Madame ALPHA Beta", "Encadreur école : Dr GAMMA Delta"]
    assert personnes_par_colonnes([lignes], True) == ["ALPHA Beta", "GAMMA Delta"]
    page = [Ligne(texte, [100.0, 900.0 + 60 * i, 800.0, 930.0 + 60 * i]) for i, texte in enumerate(lignes)]
    (zone,) = [z for z in zones_par_libelles(page, 1240, 1754, 4, CLES_V2, DATE_STAGE_V2) if z["classe"] == "ENCADRANTS"]
    assert zone["x0"] <= 100
