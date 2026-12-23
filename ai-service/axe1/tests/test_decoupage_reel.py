"""Découpage sans fuite et scellement des vrais mémoires (sous-axe 1.1, tâche J1 de DASSI Riostelle)."""

from __future__ import annotations

import argparse
import shutil
import tarfile
from pathlib import Path

import pytest
from outils_corpus_reel import pdf_scan, pdf_texte

from commun.hachage import sha256_texte
from sous_axe_1_1_corpus import decoupage_reel as dr
from sous_axe_1_1_corpus.manifeste.inventaire import ecrire_manifeste, inventorier
from sous_axe_1_1_corpus.manifeste.typologie import COLONNES_TYPOLOGIE, analyser, ecrire_csv

SUJETS = [
    "Gestion des stocks par apprentissage automatique dans une PME de Douala. ",
    "Réseau de capteurs pour la surveillance de la qualité de l'eau potable. ",
    "Optimisation de la qualité de service d'un réseau mobile urbain. ",
    "Application mobile de suivi des cotisations d'une tontine. ",
    "Détection de fraude bancaire par forêts aléatoires. ",
    "Plateforme de télémédecine pour les centres de santé ruraux. ",
    "Chiffrement léger pour objets connectés agricoles. ",
    "Prévision de la demande électrique par réseaux récurrents. ",
]


def test_cle_de_rattachement() -> None:
    assert dr.cle_rattachement("ev/ev_27_GRT_i1.pdf") == dr.cle_rattachement("ev/ev_27_GRT_i2.pdf") == ("ev", "ev_27_grt")
    assert dr.cle_rattachement("Data/D_015,5.pdf") == dr.cle_rattachement("Data/D_015.pdf") == ("Data", "d_015")
    assert dr.cle_rattachement("A/memoire.pdf") != dr.cle_rattachement("B/memoire.pdf")


@pytest.fixture(scope="module")
def corpus(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path, Path]:
    racine = tmp_path_factory.mktemp("reel")
    brut, prive = racine / "brut", racine / "prive"
    for i, sujet in enumerate(SUJETS):
        pdf_texte(brut / "lot" / f"M{i:03d}.pdf", pages=5, graine=i, texte=sujet)
    pdf_texte(brut / "ev" / "ev_01_i1.pdf", pages=5, graine=50, texte="Corps du mémoire sur les drones de cartographie. ")
    pdf_scan(brut / "ev" / "ev_01_i2.pdf", pages=1, dpi=150, graine=51)
    pdf_scan(brut / "lot" / "M000,5.pdf", pages=1, dpi=150, graine=52)
    (brut / "copie").mkdir()
    shutil.copy(brut / "lot" / "M001.pdf", brut / "copie" / "renomme.pdf")
    pdf_texte(brut / "copie" / "M002_resauve.pdf", pages=5, graine=99, texte=SUJETS[2])
    pdf_scan(brut / "scans" / "S1.pdf", pages=3, dpi=200, graine=60)
    pdf_scan(brut / "scans" / "S2.pdf", pages=3, dpi=200, graine=70)
    (brut / "lot" / "vide.pdf").write_bytes(b"")
    manifeste = inventorier(brut, "real")
    ecrire_manifeste(manifeste, prive / "manifest.csv")
    lignes, _ = analyser(brut, manifeste)
    ecrire_csv(prive / "typologie.csv", COLONNES_TYPOLOGIE, lignes)
    return brut, prive, prive / "splits"


def arguments(brut: Path, prive: Path, sortie: Path, **autres: object) -> argparse.Namespace:
    valeurs: dict[str, object] = {
        "entree": brut,
        "manifeste": prive / "manifest.csv",
        "typologie": prive / "typologie.csv",
        "sortie": sortie,
        "liens": None,
        "validation": 0.0,
        "proportion_scelle": 0.4,
        "graine": 20261216,
        "bilan": None,
    }
    valeurs.update(autres)
    return argparse.Namespace(**valeurs)


def test_decoupage_sans_fuite_et_scellement(corpus: tuple[Path, Path, Path]) -> None:
    brut, prive, sortie = corpus
    resume = dr.decouper(arguments(brut, prive, sortie, bilan=prive / "bilan.json"))
    lignes = dr.lire_csv(sortie / "splits.csv")
    partie = {rec["chemin_relatif"]: rec["partie"] for rec in lignes}
    assert partie["ev/ev_01_i1.pdf"] == partie["ev/ev_01_i2.pdf"] != ""
    assert partie["lot/M000.pdf"] == partie["lot/M000,5.pdf"]
    assert partie["lot/M001.pdf"] == partie["copie/renomme.pdf"]
    assert partie["lot/M002.pdf"] == partie["copie/M002_resauve.pdf"]
    assert partie["lot/vide.pdf"] == "" and resume["motifs_exclusion"] == {"illisible": 1}
    assert set(resume["parties"]) == {"developpement", "scelle"}
    assert resume["controles_anti_fuite"] == "0 erreur"
    arg_verif = argparse.Namespace(sortie=sortie, typologie=prive / "typologie.csv")
    assert dr.verifier(arg_verif) == []
    with tarfile.open(sortie / dr.NOM_ARCHIVE) as archive:
        noms = archive.getnames()
    assert noms and all(n.startswith("MNM-4") for n in noms), "les membres de l'archive sont anonymes"


def test_archive_deterministe(corpus: tuple[Path, Path, Path], tmp_path: Path) -> None:
    brut, prive, _ = corpus
    a = dr.decouper(arguments(brut, prive, tmp_path / "a"))
    b = dr.decouper(arguments(brut, prive, tmp_path / "b"))
    assert a["sha256_archive_scellee"] == b["sha256_archive_scellee"]
    assert (tmp_path / "a" / "splits.csv").read_bytes() == (tmp_path / "b" / "splits.csv").read_bytes()


def test_validation_par_groupes(corpus: tuple[Path, Path, Path], tmp_path: Path) -> None:
    brut, prive, _ = corpus
    resume = dr.decouper(arguments(brut, prive, tmp_path / "v", validation=0.5))
    assert set(resume["parties"]) == {"train", "validation", "scelle"}
    lignes = dr.lire_csv(tmp_path / "v" / "splits.csv")
    assert dr.verifier_fuites(lignes, {}) == []


def test_verifier_detecte_fuite_et_alteration(corpus: tuple[Path, Path, Path], tmp_path: Path) -> None:
    brut, prive, _ = corpus
    sortie = tmp_path / "t"
    dr.decouper(arguments(brut, prive, sortie))
    lignes = dr.lire_csv(sortie / "splits.csv")
    copie = next(rec for rec in lignes if rec["chemin_relatif"] == "copie/renomme.pdf")
    copie["partie"] = "scelle" if copie["partie"] == "developpement" else "developpement"
    assert any("plusieurs parties" in e for e in dr.verifier_fuites(lignes, {}))
    with open(sortie / dr.NOM_ARCHIVE, "ab") as flux:
        flux.write(b"\0")
    assert any("empreinte" in e for e in dr.verifier(argparse.Namespace(sortie=sortie, typologie=None)))


def test_empreinte_lot_identique_au_protocole() -> None:
    sha = ["b" * 64, "a" * 64]
    assert dr.empreinte_lot(sha) == sha256_texte("a" * 64 + "\n" + "b" * 64 + "\n")


def test_repartition_au_plus_fort_reste() -> None:
    assert dr.repartir({"numerique": 10, "scanne": 5}, 0.4) == {"numerique": 4, "scanne": 2}
    assert sum(dr.repartir({"a": 1, "b": 1, "c": 1}, 0.4).values()) == 1
    assert dr.repartir({"a": 3, "b": 1}, 0.5) == {"a": 2, "b": 0}
