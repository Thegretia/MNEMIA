"""Inventaire et manifeste (sous-axe 1.1, tâche J1 de HALIMATOU Sadiya)."""

from __future__ import annotations

import csv
import shutil
from pathlib import Path

import pytest
from outils_corpus_reel import pdf_texte

from commun.corpus import RegistreIdentifiants
from sous_axe_1_1_corpus.manifeste.inventaire import COLONNES, bilan, ecrire_manifeste, inventorier
from sous_axe_1_1_corpus.manifeste.verifier_manifeste import verifier

FIXTURE = Path(__file__).parent / "fixtures" / "manifeste"


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    racine = tmp_path / "corpus"
    pdf_texte(racine / "A" / "memoire_01.pdf", graine=1)
    (racine / "B").mkdir()
    shutil.copy(racine / "A" / "memoire_01.pdf", racine / "B" / "copie.pdf")
    pdf_texte(racine / "A" / "memoire_02.pdf", graine=2)
    (racine / "A" / "vide.pdf").write_bytes(b"")
    (racine / "A" / "corrompu.pdf").write_bytes(b"ceci n'est pas un pdf")
    (racine / "A" / "couverture.docx").write_bytes(b"PK\x03\x04 faux docx")
    (racine / "A" / "lot.zip").write_bytes(b"PK\x05\x06" + b"\x00" * 18)
    (racine / "A" / ".DS_Store").write_bytes(b"systeme")
    (racine / ".cache").mkdir()
    (racine / ".cache" / "x.pdf").write_bytes(b"cache")
    return racine


def test_tous_les_fichiers_sont_inventories(corpus: Path) -> None:
    lignes = inventorier(corpus, "real")
    chemins = [rec["chemin_relatif"] for rec in lignes]
    assert chemins == sorted(chemins)
    assert set(chemins) == {
        "A/memoire_01.pdf",
        "A/memoire_02.pdf",
        "A/vide.pdf",
        "A/corrompu.pdf",
        "A/couverture.docx",
        "A/lot.zip",
        "B/copie.pdf",
    }
    assert {rec["source_kind"] for rec in lignes} == {"real"}


def test_etats_et_anomalies(corpus: Path) -> None:
    par_chemin = {rec["chemin_relatif"]: rec for rec in inventorier(corpus)}
    assert par_chemin["A/memoire_02.pdf"]["etat_lecture"] == "ok"
    assert par_chemin["A/vide.pdf"]["anomalie"] == "fichier_vide"
    assert par_chemin["A/corrompu.pdf"]["anomalie"] == "pdf_corrompu"
    assert (par_chemin["A/couverture.docx"]["etat_lecture"], par_chemin["A/couverture.docx"]["anomalie"]) == (
        "a_convertir",
        "format_non_pdf",
    )
    assert (par_chemin["A/lot.zip"]["etat_lecture"], par_chemin["A/lot.zip"]["anomalie"]) == ("a_extraire", "archive")
    assert "doublon" in par_chemin["B/copie.pdf"]["anomalie"]
    assert par_chemin["B/copie.pdf"]["document_id"] == par_chemin["A/memoire_01.pdf"]["document_id"]


def test_identifiant_stable_au_renommage_et_au_deplacement(corpus: Path, tmp_path: Path) -> None:
    chemin_registre = tmp_path / "prive" / "registre_identifiants.json"
    registre = RegistreIdentifiants(chemin_registre)
    avant = {rec["chemin_relatif"]: rec["document_id"] for rec in inventorier(corpus, "real", registre)}
    registre.enregistrer()
    (corpus / "C").mkdir()
    (corpus / "A" / "memoire_02.pdf").rename(corpus / "C" / "nouveau nom.pdf")
    apres = {rec["chemin_relatif"]: rec["document_id"] for rec in inventorier(corpus, "real", RegistreIdentifiants(chemin_registre))}
    assert apres["C/nouveau nom.pdf"] == avant["A/memoire_02.pdf"]
    assert all(i.startswith("MNM-4") and len(i) == 10 for i in apres.values())


def test_synthetique_identifie_par_le_nom(tmp_path: Path) -> None:
    pdf_texte(tmp_path / "MNM-702001.pdf", graine=3)
    pdf_texte(tmp_path / "SYN-MEM-0001_SCAN.pdf", graine=4)
    lignes = {rec["nom_fichier"]: rec for rec in inventorier(tmp_path, "synthetic")}
    assert lignes["MNM-702001.pdf"]["document_id"] == "MNM-702001"
    assert lignes["SYN-MEM-0001_SCAN.pdf"]["document_id"] == ""
    assert "identifiant_hors_contrat" in lignes["SYN-MEM-0001_SCAN.pdf"]["anomalie"]
    ecrire_manifeste(list(lignes.values()), tmp_path / "m.csv")
    erreurs, _ = verifier(tmp_path, tmp_path / "m.csv")
    assert not [e for e in erreurs if "document_id" in e or "identifiant" in e]


def test_verifier_contre_le_registre(corpus: Path, tmp_path: Path) -> None:
    registre = RegistreIdentifiants(None)
    ecrire_manifeste(inventorier(corpus, "real", registre), tmp_path / "manifest.csv")
    assert verifier(corpus, tmp_path / "manifest.csv", registre)[0] == []
    autre = RegistreIdentifiants(None)
    autre.identifiant("0" * 64)  # registre décalé : les identifiants ne correspondent plus
    assert any("registre" in e for e in verifier(corpus, tmp_path / "manifest.csv", autre)[0])


def test_inventaire_deterministe(corpus: Path, tmp_path: Path) -> None:
    ecrire_manifeste(inventorier(corpus), tmp_path / "m1.csv")
    ecrire_manifeste(inventorier(corpus), tmp_path / "m2.csv")
    assert (tmp_path / "m1.csv").read_bytes() == (tmp_path / "m2.csv").read_bytes()


def test_verifier_accepte_un_manifeste_complet(corpus: Path, tmp_path: Path) -> None:
    ecrire_manifeste(inventorier(corpus, "real"), tmp_path / "manifest.csv")
    erreurs, total = verifier(corpus, tmp_path / "manifest.csv")
    assert (erreurs, total) == ([], 7)


def test_verifier_signale_oubli_et_modification(corpus: Path, tmp_path: Path) -> None:
    lignes = inventorier(corpus)
    ecrire_manifeste([rec for rec in lignes if rec["chemin_relatif"] != "A/lot.zip"], tmp_path / "manifest.csv")
    pdf_texte(corpus / "A" / "memoire_02.pdf", graine=99)
    erreurs, _ = verifier(corpus, tmp_path / "manifest.csv")
    assert any("absent du manifeste : A/lot.zip" in e for e in erreurs)
    assert any("A/memoire_02.pdf" in e and ("sha256" in e or "taille" in e) for e in erreurs)


def test_bilan_sans_nom_de_fichier(corpus: Path) -> None:
    resume = bilan(inventorier(corpus))
    assert resume["fichiers"] == 7 and resume["identifiants_distincts"] == 6
    assert "memoire" not in str(resume)


def test_fixture_historique_toujours_valide() -> None:
    erreurs, total = verifier(FIXTURE / "donnees_test", FIXTURE / "manifest.csv")
    assert erreurs == [] and total == 4
    with open(FIXTURE / "manifest.csv", newline="", encoding="utf-8") as flux:
        assert csv.DictReader(flux).fieldnames == COLONNES
