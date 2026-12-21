"""Chiffrement du test scellé : aller-retour, mot de passe erroné, altération, empreinte publiée."""

from __future__ import annotations

from pathlib import Path

import pytest

import sous_axe_1_1_corpus.chiffrer_scelle as cs
from commun.hachage import sha256_fichier

MOT_DE_PASSE = "mot de passe de test assez long"


@pytest.fixture(autouse=True)
def scrypt_rapide(monkeypatch: pytest.MonkeyPatch) -> None:
    """scrypt allégé pour les tests ; les paramètres réels sont relus dans l'en-tête au déchiffrement."""
    monkeypatch.setattr(cs, "SCRYPT_N", 1 << 10)


@pytest.fixture
def archive(tmp_path: Path) -> Path:
    chemin = tmp_path / "test_scelle_v1.tar"
    chemin.write_bytes(bytes(range(256)) * 9000)  # plus d'un bloc de lecture
    return chemin


def test_aller_retour(tmp_path: Path, archive: Path) -> None:
    attendue = sha256_fichier(archive)
    chiffre = tmp_path / "a.chiffre"
    empreinte = cs.chiffrer(archive, chiffre, MOT_DE_PASSE, attendue)
    assert empreinte == sha256_fichier(chiffre) and archive.read_bytes() not in chiffre.read_bytes()
    entete, _ = cs.lire_entete(chiffre)
    assert entete["sha256_clair"] == attendue and entete["kdf"]["n"] == 1 << 10
    restituee = tmp_path / "restituee.tar"
    assert cs.dechiffrer(chiffre, restituee, MOT_DE_PASSE, attendue) == attendue
    assert restituee.read_bytes() == archive.read_bytes()


def test_mot_de_passe_errone_ne_laisse_rien(tmp_path: Path, archive: Path) -> None:
    chiffre = tmp_path / "a.chiffre"
    cs.chiffrer(archive, chiffre, MOT_DE_PASSE, None)
    with pytest.raises(cs.ErreurScelle, match="authentification"):
        cs.dechiffrer(chiffre, tmp_path / "x.tar", MOT_DE_PASSE + "!", None)
    assert not list(tmp_path.glob("x.tar*"))


def test_alteration_detectee(tmp_path: Path, archive: Path) -> None:
    chiffre = tmp_path / "a.chiffre"
    cs.chiffrer(archive, chiffre, MOT_DE_PASSE, None)
    contenu = bytearray(chiffre.read_bytes())
    contenu[len(contenu) // 2] ^= 1
    chiffre.write_bytes(bytes(contenu))
    with pytest.raises(cs.ErreurScelle):
        cs.dechiffrer(chiffre, tmp_path / "x.tar", MOT_DE_PASSE, None)


def test_refus_si_empreinte_differente_ou_mot_de_passe_court(tmp_path: Path, archive: Path) -> None:
    with pytest.raises(cs.ErreurScelle, match="empreinte publiée"):
        cs.chiffrer(archive, tmp_path / "a.chiffre", MOT_DE_PASSE, "0" * 64)
    with pytest.raises(cs.ErreurScelle, match="trop court"):
        cs.chiffrer(archive, tmp_path / "a.chiffre", "court", None)


def test_fichiers_d_empreinte(tmp_path: Path) -> None:
    publie = tmp_path / "test_scelle_v1.sha256"
    publie.write_text("abc123  test_scelle_v1.tar\n", encoding="utf-8")
    assert cs.empreinte_publiee(publie) == "abc123"
    assert cs.fichier_empreinte_chiffree(publie).name == "test_scelle_v1.chiffre.sha256"
