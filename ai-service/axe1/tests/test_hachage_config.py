from pathlib import Path

import pytest

from commun.config import VARIABLE_DONNEES, charger_configuration
from commun.hachage import ecrire_sha256sums, sha256_fichier, verifier_sha256sums


def test_sha256_connu(tmp_path: Path) -> None:
    fichier = tmp_path / "a.txt"
    fichier.write_bytes(b"abc")
    assert sha256_fichier(fichier) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_verification_detecte_une_alteration(tmp_path: Path) -> None:
    fichier = tmp_path / "a.txt"
    fichier.write_bytes(b"abc")
    sommes = tmp_path / "SHA256SUMS"
    ecrire_sha256sums([fichier], tmp_path, sommes)
    assert verifier_sha256sums(sommes, tmp_path) == []
    fichier.write_bytes(b"abd")
    assert verifier_sha256sums(sommes, tmp_path) == ["a.txt"]


def test_racine_des_donnees_par_variable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE_DONNEES, str(tmp_path))
    config = charger_configuration()
    assert config.chemin("pdf") == tmp_path / "corpus" / "pdf"
