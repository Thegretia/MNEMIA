"""Compléments de tests du manifeste (sous-axe 1.1) : images, splits et valeurs interdites."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from outils_corpus_reel import pdf_texte
from PIL import Image

from sous_axe_1_1_corpus.manifeste.inventaire import ecrire_manifeste, inventorier
from sous_axe_1_1_corpus.manifeste.verifier_manifeste import verifier


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    racine = tmp_path / "corpus"
    pdf_texte(racine / "A" / "memoire_01.pdf", graine=1)
    (racine / "B").mkdir()
    shutil.copy(racine / "A" / "memoire_01.pdf", racine / "B" / "copie.pdf")
    Image.new("RGB", (40, 30), "white").save(racine / "A" / "page.png")
    (racine / "A" / "mauvaise.jpg").write_bytes(b"ceci n'est pas une image")
    (racine / "A" / "vide.jpg").write_bytes(b"")
    return racine


def _ecrire(corpus: Path, tmp_path: Path, modifications: dict[str, dict[str, str]]) -> Path:
    """Inventorie le corpus, applique des valeurs par chemin et écrit le manifeste."""
    lignes = inventorier(corpus)
    for ligne in lignes:
        ligne.update(modifications.get(ligne["chemin_relatif"], {}))
    chemin = tmp_path / "manifest.csv"
    ecrire_manifeste(lignes, chemin)
    return chemin


def test_images_valide_corrompue_et_vide(corpus: Path) -> None:
    par_chemin = {rec["chemin_relatif"]: rec for rec in inventorier(corpus)}
    assert par_chemin["A/page.png"]["etat_lecture"] == "ok"
    assert par_chemin["A/page.png"]["anomalie"] == ""
    assert par_chemin["A/mauvaise.jpg"]["etat_lecture"] == "illisible"
    assert "image_corrompue" in par_chemin["A/mauvaise.jpg"]["anomalie"]
    assert par_chemin["A/vide.jpg"]["etat_lecture"] == "illisible"
    assert "fichier_vide" in par_chemin["A/vide.jpg"]["anomalie"]


def test_verifier_accepte_un_corpus_avec_images(corpus: Path, tmp_path: Path) -> None:
    manifeste = _ecrire(corpus, tmp_path, {})
    erreurs, total = verifier(corpus, manifeste)
    assert (erreurs, total) == ([], 5)


def test_copies_exactes_dans_des_splits_differents_sont_refusees(corpus: Path, tmp_path: Path) -> None:
    manifeste = _ecrire(
        corpus,
        tmp_path,
        {"A/memoire_01.pdf": {"split": "train"}, "B/copie.pdf": {"split": "test"}},
    )
    erreurs, _ = verifier(corpus, manifeste)
    assert any("fuite" in e for e in erreurs)


def test_copies_exactes_dans_le_meme_split_sont_acceptees(corpus: Path, tmp_path: Path) -> None:
    manifeste = _ecrire(
        corpus,
        tmp_path,
        {"A/memoire_01.pdf": {"split": "train"}, "B/copie.pdf": {"split": "train"}},
    )
    erreurs, _ = verifier(corpus, manifeste)
    assert erreurs == []


def test_valeurs_interdites_dans_les_colonnes_de_l_equipe(corpus: Path, tmp_path: Path) -> None:
    manifeste = _ecrire(
        corpus,
        tmp_path,
        {
            "A/page.png": {
                "split": "valid",
                "source_kind": "inconnu",
                "document_type": "livre",
            }
        },
    )
    erreurs, _ = verifier(corpus, manifeste)
    for colonne in ("split", "source_kind", "document_type"):
        assert any(f"valeur interdite dans {colonne}" in e for e in erreurs)


def test_fichier_supprime_apres_l_inventaire(corpus: Path, tmp_path: Path) -> None:
    manifeste = _ecrire(corpus, tmp_path, {})
    (corpus / "A" / "page.png").unlink()
    erreurs, _ = verifier(corpus, manifeste)
    assert any("fichier manquant : A/page.png" in e for e in erreurs)
