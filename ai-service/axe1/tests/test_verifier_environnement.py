"""Environnement et reproductibilité (tâche J2 de NGETCHOU)."""

from __future__ import annotations

from pathlib import Path

from integration_recette.verifier_environnement import comparer_versions, conflits, lire_epinglages, reproductibilite


def test_lecture_des_epinglages(tmp_path: Path) -> None:
    fichier = tmp_path / "requirements.txt"
    fichier.write_text("# commentaire\n-r autre.txt\nPyYAML==6.0.5\ncelery[redis]==5.7.0  # file\nnumpy>=2\n", encoding="utf-8")
    assert lire_epinglages(fichier) == {"pyyaml": "6.0.5", "celery": "5.7.0"}
    assert lire_epinglages(tmp_path / "absent.txt") == {}


def test_comparaison_des_versions() -> None:
    installees = {"torch": "2.14.1+cpu", "numpy": "2.5.3"}
    lignes = comparer_versions({"torch": "2.14.1", "numpy": "2.5.5", "scipy": "1.18.1"}, installees.get)
    statuts = {ligne["paquet"]: ligne["statut"] for ligne in lignes}
    assert statuts == {"torch": "ok", "numpy": "different", "scipy": "absent"}


def test_conflits_racine_axe() -> None:
    messages = conflits(
        {"pypdf": "6.17.0", "opencv-python-headless": "5.1.0.95", "torch": "2.14.1"},
        {"pypdf": "7.4.0", "opencv-python": "5.1.0.95", "torch": "2.14.1"},
        lambda nom: "5.1.0.95" if nom in ("opencv-python", "opencv-python-headless") else None,
    )
    assert any(m.startswith("pypdf") for m in messages)
    assert any("déclaré sous 2" in m for m in messages)
    assert any("installé sous 2" in m for m in messages)
    assert not any(m.startswith("torch") for m in messages)


def test_meme_graine_memes_scores() -> None:
    resultat = reproductibilite(11)
    assert resultat["meme_graine_identique"] and resultat["ecart_max_meme_graine"] == 0.0
    assert resultat["autre_graine_differente"]
