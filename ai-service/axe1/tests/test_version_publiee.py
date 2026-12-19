"""Version publiée : manifeste, contrôle des empreintes et chargement de la chaîne sans registre."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from commun.config import charger_configuration
from commun.hachage import sha256_fichier
from integration_recette import pipeline
from integration_recette.version_publiee import (
    RACINE_PUBLIEE,
    ErreurVersionPubliee,
    composants_depuis_resultats,
    ecrire_manifeste,
    fichiers_de_poids,
    lire_manifeste,
    verifier,
    versions_disponibles,
)


def _version_factice(racine: Path, version: str = "v9.9.9") -> dict[str, str]:
    dossier = racine / version / "classification"
    empreintes: dict[str, str] = {}
    for nom in ("img", "txt"):
        fichier = dossier / nom / f"{nom}.bin"
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_bytes(nom.encode())
        empreintes[nom] = sha256_fichier(fichier)
    composants = {
        "classification": {
            "poids_image": 0.0,
            "seuil": 0.5,
            "seuil_image_seule": 0.1,
            "image": {"nom": "img", "dossier": f"{version}/classification/img", "empreintes": {"img.bin": empreintes["img"]}},
            "texte": {"nom": "txt", "dossier": f"{version}/classification/txt", "empreintes": {"txt.bin": empreintes["txt"]}},
        },
        "detection": {"methode": "heuristique"},
        "extraction": {"moteur": "tesseract", "marge": 0.005, "pretraitement": "fond"},
    }
    ecrire_manifeste(version, composants, {}, "Personne Test", "test", racine)
    return empreintes


def test_manifeste_ecrit_relu_et_verifie(tmp_path: Path) -> None:
    _version_factice(tmp_path)
    assert versions_disponibles(tmp_path) == ["v9.9.9"]
    entree = verifier("v9.9.9", tmp_path)
    assert entree["publie_par"] == "Personne Test"
    assert set(fichiers_de_poids(entree["composants"])) == {"v9.9.9/classification/img/img.bin", "v9.9.9/classification/txt/txt.bin"}


def test_fichier_modifie_refuse(tmp_path: Path) -> None:
    _version_factice(tmp_path)
    (tmp_path / "v9.9.9" / "classification" / "img" / "img.bin").write_bytes(b"autre contenu")
    with pytest.raises(ErreurVersionPubliee, match="empreinte"):
        verifier("v9.9.9", tmp_path)


def test_fichier_absent_et_version_inconnue(tmp_path: Path) -> None:
    _version_factice(tmp_path)
    (tmp_path / "v9.9.9" / "classification" / "txt" / "txt.bin").unlink()
    with pytest.raises(ErreurVersionPubliee, match="absent"):
        verifier("v9.9.9", tmp_path)
    with pytest.raises(ErreurVersionPubliee, match="non publiée"):
        lire_manifeste("v0.0.1", tmp_path)


def test_publication_exige_un_nom(tmp_path: Path) -> None:
    with pytest.raises(PermissionError):
        ecrire_manifeste("v1", {}, {}, "  ", "test", tmp_path)


def test_manifeste_incoherent(tmp_path: Path) -> None:
    chemin = tmp_path / "v1" / "version.json"
    chemin.parent.mkdir()
    chemin.write_text(json.dumps({"version": "v2", "composants": {}}), encoding="utf-8")
    with pytest.raises(ErreurVersionPubliee, match="au lieu de"):
        lire_manifeste("v1", tmp_path)


def test_version_figee_v050_publiee_et_conforme() -> None:
    """Le manifeste versionné de v0.5.0 correspond aux résultats et aux poids du dépôt."""
    entree = verifier("v0.5.0")
    composants, _ = composants_depuis_resultats("v0.5.0", "regle")
    assert entree["composants"] == composants
    assert composants["classification"]["texte"]["nom"] == "tfidf_lr"


def test_pipeline_sans_registre_charge_la_version_publiee(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MNEMIA_AXE1_DONNEES", str(tmp_path))
    config = charger_configuration()
    entree, racine = pipeline.entree_de_version(config, None, "auto")
    # La version chargée par défaut est celle de la configuration (projet.version), publiée dans modeles_publies.
    attendue = "v" + str(config.section("projet")["version"]).removeprefix("v")
    assert racine == RACINE_PUBLIEE and entree["version"] == attendue
    with pytest.raises(RuntimeError):
        pipeline.entree_de_version(config, None, "registre")
    with pytest.raises(ValueError):
        pipeline.entree_de_version(config, None, "inconnue")


def test_orientation_par_defaut_inactive_pour_la_version_figee(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MNEMIA_AXE1_DONNEES", str(tmp_path))
    modeles = pipeline.charger_version(charger_configuration(), "v0.5.0", "publiee")
    assert modeles.orientation is not None and modeles.orientation["active"] is False
