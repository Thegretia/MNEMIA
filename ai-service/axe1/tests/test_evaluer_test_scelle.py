"""Garde-fous de l'ouverture du test scellé, vérifiés sur une racine de données temporaire."""

from datetime import date
from pathlib import Path

import pytest

from commun.config import Configuration, charger_configuration
from integration_recette.boucle_controlee.gerer_registre import promouvoir_initiale
from integration_recette.boucle_controlee.registre import enregistrer_candidat
from integration_recette.evaluer_test_scelle import verifier_garde_fous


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
