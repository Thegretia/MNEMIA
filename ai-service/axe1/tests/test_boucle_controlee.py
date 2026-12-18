from pathlib import Path

import pytest

from integration_recette.boucle_controlee.gerer_registre import promouvoir_initiale
from integration_recette.boucle_controlee.promotion import ajouter_a_la_file, enregistrer_correction, porte_de_promotion
from integration_recette.boucle_controlee.registre import enregistrer_candidat, lire, promouvoir, retour_arriere, version_active


def test_porte_refuse_une_regression() -> None:
    verite = [1] * 20
    decision = porte_de_promotion(verite, [0] * 20, [1] * 20, [1, 0], [0, 0])
    assert not decision["autorisee"] and decision["regressions"] == 1


def test_porte_accepte_un_gain_significatif() -> None:
    verite = [1] * 20
    decision = porte_de_promotion(verite, [0] * 10 + [1] * 10, [1] * 20, [1, 0], [1, 0])
    assert decision["autorisee"]


def test_porte_refuse_un_gain_non_significatif() -> None:
    verite = [1] * 4
    decision = porte_de_promotion(verite, [0, 1, 1, 1], [1, 1, 1, 1], [], [])
    assert not decision["autorisee"]


def test_cycle_promotion_puis_retour_arriere(tmp_path: Path) -> None:
    registre = tmp_path / "registre.json"
    ouverte = {"autorisee": True, "motif": "test"}
    enregistrer_candidat(registre, "v1", {}, {})
    promouvoir(registre, "v1", "Responsable", ouverte)
    enregistrer_candidat(registre, "v2", {}, {})
    with pytest.raises(PermissionError):
        promouvoir(registre, "v2", "", ouverte)
    with pytest.raises(PermissionError):
        promouvoir(registre, "v2", "Responsable", {"autorisee": False, "motif": "fermée"})
    promouvoir(registre, "v2", "Responsable", ouverte)
    assert version_active(registre)["version"] == "v2"
    assert retour_arriere(registre, "Responsable", "régression observée") == "v1"
    assert lire(registre)["versions"]["v2"]["statut"] == "retire"


def test_file_et_corrections(tmp_path: Path) -> None:
    file = tmp_path / "file.jsonl"
    ajouter_a_la_file(file, "MNM-000001", 1, "confiance OCR basse", "texte", 0.4)
    assert file.read_text(encoding="utf-8").count("\n") == 1
    chemin = enregistrer_correction(tmp_path / "corrections", "MNM-000001", "theme", "Ancien", "Nouveau", "Relecteur")
    assert chemin.exists()
    with pytest.raises(PermissionError):
        enregistrer_correction(tmp_path / "corrections", "MNM-000001", "theme", "a", "b", " ")


def test_promotion_initiale_refusee_si_une_version_est_active(tmp_path: Path) -> None:
    registre = tmp_path / "registre.json"
    enregistrer_candidat(registre, "v1", {}, {})
    enregistrer_candidat(registre, "v2", {}, {})
    promouvoir_initiale(registre, "v1", "Responsable")
    with pytest.raises(PermissionError):
        promouvoir_initiale(registre, "v2", "Responsable")
