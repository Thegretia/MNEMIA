"""Référence figée de la recette et contrôle avant ouverture du test scellé (tâches J4 et J5 de DASSI)."""

from __future__ import annotations

import hashlib
from datetime import date
from pathlib import Path
from typing import Any

from commun.config import Configuration
from integration_recette.reference_recette import (
    ATTENTE,
    AVERTISSEMENT,
    KO,
    NOM_ARCHIVE,
    OK,
    Controle,
    construire_reference,
    controle_archive,
    controle_date,
    controle_journal_ouverture,
    controle_poids,
    controle_reference,
    controle_registre,
    controler,
    lire_poids,
    verdict,
)

CONTENU_ARCHIVE = b"contenu de test"
EMPREINTE = hashlib.sha256(CONTENU_ARCHIVE).hexdigest()
REFERENCE: dict[str, Any] = {
    "test_scelle": {"sha256_publie": EMPREINTE, "date_ouverture_minimale": "2026-12-20"},
    "poids": {"v0.5.0/a.joblib": hashlib.sha256(b"a").hexdigest()},
}


def _config(racine: Path) -> Configuration:
    brute = {"chemins": {"scelle": "scelle", "modeles": "modeles"}, "boucle": {"registre": "modeles/registre.json"}}
    return Configuration(brute=brute, racine_donnees=racine)


def test_lecture_des_empreintes_de_poids(tmp_path: Path) -> None:
    fichier = tmp_path / "poids.sha256"
    fichier.write_text("abc  v0.5.0/x/y.pt\n\ndef  v0.5.0/z.json\n", encoding="utf-8")
    assert lire_poids(fichier) == {"v0.5.0/x/y.pt": "abc", "v0.5.0/z.json": "def"}


def test_archive_absente_puis_alteree_puis_conforme(tmp_path: Path) -> None:
    config = _config(tmp_path)
    assert controle_archive(config, REFERENCE).statut == KO
    (tmp_path / "scelle").mkdir()
    archive = tmp_path / "scelle" / NOM_ARCHIVE
    archive.write_bytes(b"autre contenu")
    assert controle_archive(config, REFERENCE).statut == KO
    archive.write_bytes(CONTENU_ARCHIVE)
    assert controle_archive(config, REFERENCE).statut == OK


def test_journal_d_ouverture_existant_bloque(tmp_path: Path) -> None:
    config = _config(tmp_path)
    assert controle_journal_ouverture(config).statut == OK
    (tmp_path / "scelle").mkdir()
    (tmp_path / "scelle" / "journal_ouverture.json").write_text("{}", encoding="utf-8")
    assert controle_journal_ouverture(config).statut == KO


def test_version_non_promue_ou_sans_nom() -> None:
    assert controle_registre({"actif": None, "historique": []}, "v0.5.0").statut == KO
    sans_nom = {"actif": "v0.5.0", "historique": [{"action": "promotion", "version": "v0.5.0", "valide_par": " ", "date": "d"}]}
    assert controle_registre(sans_nom, "v0.5.0").statut == KO
    nominative = {
        "actif": "v0.5.0",
        "historique": [{"action": "promotion", "version": "v0.5.0", "valide_par": "A. Nom", "date": "2026-12-19"}],
    }
    controle = controle_registre(nominative, "v0.5.0")
    assert controle.statut == OK and "A. Nom" in controle.detail


def test_poids_conformes_absents_ou_divergents(tmp_path: Path) -> None:
    assert controle_poids(tmp_path, REFERENCE).statut == AVERTISSEMENT
    (tmp_path / "v0.5.0").mkdir()
    cible = tmp_path / "v0.5.0" / "a.joblib"
    cible.write_bytes(b"modifie")
    assert controle_poids(tmp_path, REFERENCE).statut == KO
    cible.write_bytes(b"a")
    assert controle_poids(tmp_path, REFERENCE).statut == OK


def test_date_avant_et_le_jour_de_l_ouverture() -> None:
    assert controle_date(date(2026, 12, 19), REFERENCE).statut == ATTENTE
    assert controle_date(date(2026, 12, 20), REFERENCE).statut == OK


def test_reference_modifiee_est_signalee() -> None:
    reference = {"poids": {"a": "1"}, "test_scelle": {"x": 1}}
    assert controle_reference(reference, {"poids": {"a": "1"}, "test_scelle": {"x": 1}}).statut == OK
    controle = controle_reference(reference, {"poids": {"a": "2"}, "test_scelle": {"x": 1}})
    assert controle.statut == KO and "poids" in controle.detail


def test_ordre_des_verdicts() -> None:
    ok, attente, ko = Controle("a", OK, ""), Controle("b", ATTENTE, ""), Controle("c", KO, "")
    assert verdict([ok]) == "PRET"
    assert verdict([ok, attente]) == "EN ATTENTE"
    assert verdict([ok, attente, ko]) == "NON PRET"


def test_la_reference_est_deterministe(tmp_path: Path) -> None:
    config = _config(tmp_path)
    config.brute.update(
        decoupage={"date_ouverture_test": "2026-12-20"},
        classification={"rappel_objectif": 0.85},
        detection={"map_cible": 0.4},
        extraction={"exactitude_cible": 0.55, "temps_cible_s_par_page": 30.0},
    )
    assert construire_reference(config, "v0.5.0") == construire_reference(config, "v0.5.0")


def test_controle_complet_sans_donnees_n_autorise_pas_l_ouverture(tmp_path: Path) -> None:
    config = _config(tmp_path)
    config.brute.update(
        decoupage={"date_ouverture_test": "2026-12-20"},
        classification={"rappel_objectif": 0.85},
        detection={"map_cible": 0.4},
        extraction={"exactitude_cible": 0.55, "temps_cible_s_par_page": 30.0},
    )
    controles = controler(config, "v0.5.0", date(2026, 12, 20), verificateur_fuite=lambda _c: Controle("contrôle anti-fuite", OK, "simulé"))
    assert len(controles) == 7
    assert verdict(controles) == "NON PRET"
    assert {c.nom for c in controles if c.statut == KO} >= {"archive scellée", "promotion de la version"}
