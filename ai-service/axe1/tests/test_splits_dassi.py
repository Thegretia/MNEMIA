"""Splits et test scellé de DASSI Riostelle (tâche J1), sur le corpus au format de la chaîne."""

from __future__ import annotations

import json
import shutil
import tarfile
from pathlib import Path

import pytest
from outils_corpus_mnm import creer_corpus

from commun.config import RACINE_AXE1
from sous_axe_1_1_corpus.splits_dassi import generer_splits_mnemia as gs


@pytest.fixture()
def corpus(tmp_path: Path) -> Path:
    racine = tmp_path / "donnees"
    creer_corpus(racine, n=40)
    return racine


def _generer(racine: Path, out: Path, **kw):
    return gs.generer(racine / "corpus" / "manifest" / "documents.json", racine, out, kw.get("test", 0.2), kw.get("val", 0.2), 7)


def test_partition_complete_disjointe_et_stratifiee(corpus: Path, tmp_path: Path) -> None:
    audit = _generer(corpus, tmp_path / "out")
    assert sum(audit["effectifs"].values()) == 40
    parties = {n: set((tmp_path / "out" / f"{n}.txt").read_text().split()) for n in gs.SPLITS}
    assert not parties["entrainement"] & parties["test"] and not parties["validation"] & parties["test"]
    assert all(set(audit["classes"][n]) == {"memoire", "autre"} for n in gs.SPLITS)
    assert 6 <= audit["effectifs"]["test"] <= 10


def test_reproductible_a_l_octet(corpus: Path, tmp_path: Path) -> None:
    a = _generer(corpus, tmp_path / "a")
    b = _generer(corpus, tmp_path / "b")
    assert a["sha256_archive_test"] == b["sha256_archive_test"]
    assert (tmp_path / "a" / "test_scelle.sha256").read_text().split()[0] == a["sha256_archive_test"]


def test_archive_ne_contient_que_le_test(corpus: Path, tmp_path: Path) -> None:
    _generer(corpus, tmp_path / "out")
    test = set((tmp_path / "out" / "test.txt").read_text().split())
    with tarfile.open(tmp_path / "out" / gs.NOM_ARCHIVE) as archive:
        noms = archive.getnames()
        manifeste = json.load(archive.extractfile("manifest/documents.json"))  # type: ignore[arg-type]
    assert {d["doc_id"] for d in manifeste["documents"]} == test
    ids_fichiers = {n.split("/")[-1][:10] for n in noms if n.startswith("corpus/")}
    assert ids_fichiers == test


def test_groupe_jamais_coupe(corpus: Path, tmp_path: Path) -> None:
    chemin = corpus / "corpus" / "manifest" / "documents.json"
    manifeste = json.loads(chemin.read_text())
    for d in manifeste["documents"][:6]:
        d["groupe"] = "G-COMMUN"
    chemin.write_text(json.dumps(manifeste))
    _generer(corpus, tmp_path / "out")
    cote = {n: set((tmp_path / "out" / f"{n}.txt").read_text().split()) for n in gs.SPLITS}
    lies = {d["doc_id"] for d in manifeste["documents"][:6]}
    assert sum(1 for ids in cote.values() if ids & lies) == 1


def test_copie_exacte_entre_groupes_refusee(corpus: Path, tmp_path: Path) -> None:
    pages = corpus / "corpus" / "pages"
    shutil.copy(pages / "MNM-000001_p1.png", pages / "MNM-000003_p1.png")
    chemin = corpus / "corpus" / "manifest" / "documents.json"
    with pytest.raises(ValueError, match="groupes différents"):
        _generer(corpus, tmp_path / "out")
    manifeste = json.loads(chemin.read_text())
    for d in manifeste["documents"]:
        if d["doc_id"] in ("MNM-000001", "MNM-000003"):
            d["groupe"] = "G-DOUBLON"
    chemin.write_text(json.dumps(manifeste))
    assert _generer(corpus, tmp_path / "out")["recouvrement_groupes"] is False


def test_identifiant_hors_contrat_refuse(corpus: Path, tmp_path: Path) -> None:
    chemin = corpus / "corpus" / "manifest" / "documents.json"
    manifeste = json.loads(chemin.read_text())
    manifeste["documents"][0]["doc_id"] = "DOC_0001"
    chemin.write_text(json.dumps(manifeste))
    with pytest.raises(ValueError, match="hors contrat"):
        _generer(corpus, tmp_path / "out")


def test_sortie_refusee_dans_le_depot(corpus: Path) -> None:
    with pytest.raises(ValueError, match="dépôt Git"):
        _generer(corpus, RACINE_AXE1 / "resultats" / "splits_interdits")
    assert not (RACINE_AXE1 / "resultats" / "splits_interdits").exists()


def test_ancien_format_accepte(corpus: Path, tmp_path: Path) -> None:
    manifeste = json.loads((corpus / "corpus" / "manifest" / "documents.json").read_text())["documents"]
    ancien = [{"doc_id": d["doc_id"], "label": d["label"], "group_id": d["groupe"], "files": [d["fichier"]]} for d in manifeste]
    (tmp_path / "ancien.json").write_text(json.dumps(ancien))
    audit = gs.generer(tmp_path / "ancien.json", corpus, tmp_path / "out", 0.2, 0.2, 7)
    assert sum(audit["effectifs"].values()) == 40


def test_trop_peu_de_groupes(tmp_path: Path) -> None:
    racine = tmp_path / "petit"
    creer_corpus(racine, n=10)
    with pytest.raises(ValueError, match="groupes indépendants"):
        _generer(racine, tmp_path / "out")
