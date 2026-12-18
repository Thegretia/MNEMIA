"""Lecteur commun du corpus (identifiants MNM-XXXXXX) et travaux qui le consomment."""

import csv
import json
import sys
from pathlib import Path

import pytest
from outils_corpus_mnm import creer_corpus

from commun import corpus as c

DET = Path(__file__).resolve().parents[1] / "sous_axe_1_3_detection" / "yolo"


@pytest.fixture()
def donnees(tmp_path, monkeypatch):
    racine = tmp_path / "donnees"
    creer_corpus(racine, n=10)
    monkeypatch.setenv("MNEMIA_AXE1_DONNEES", str(racine))
    return racine


def test_identifiants_et_plages():
    assert c.verifier_doc_id("MNM-000123") == "MNM-000123"
    for faux in ("DOC-0123456789abcdef", "SYN-MEM-0001", "MNM-12345", "mnm-000001"):
        with pytest.raises(ValueError):
            c.verifier_doc_id(faux)
    assert c.id_scan_simule("MNM-000123") == "MNM-500123"
    assert c.id_scan_simule("MNM-300001") == "MNM-800001"
    assert c.id_source_du_scan("MNM-500123") == "MNM-000123"
    with pytest.raises(ValueError):
        c.id_scan_simule("MNM-500123")
    assert c.doc_id_depuis_nom("/x/MNM-000012_p1.png") == "MNM-000012"
    assert c.doc_id_depuis_nom("DOC-0123.png") is None


def test_boites_aller_retour():
    b = {"classe": "THEME", "x0": 10.0, "y0": 20.0, "x1": 110.0, "y1": 60.0}
    assert c.boite_xywh(b) == [10.0, 20.0, 100.0, 40.0]
    assert c.boite_contrat("titre", [10, 20, 100, 40], 0.91234) == dict(b, confiance=0.9123)
    with pytest.raises(ValueError):
        c.boite_contrat("logo", [0, 0, 1, 1])


def test_corpus_charge_avec_decoupage(donnees):
    docs = c.charger_corpus()
    assert [d.doc_id for d in docs] == sorted(d.doc_id for d in docs)
    assert {d.split for d in docs if d.pli == 0} == {"validation"}
    assert len(c.du_split(docs, "entrainement")) + len(c.du_split(docs, "validation")) == len(docs)
    memoire = next(d for d in docs if d.label == "memoire")
    assert len(memoire.boites) == 4 and memoire.page1.is_file() and memoire.cible == 1
    with pytest.raises(ValueError):
        c.du_split(docs, "test")


def test_document_hors_developpement_refuse(donnees):
    chemin = donnees / "corpus" / "splits" / "decoupage.json"
    decoupage = json.loads(chemin.read_text())
    decoupage["developpement"].remove("MNM-000003")
    chemin.write_text(json.dumps(decoupage))
    with pytest.raises(RuntimeError):
        c.charger_corpus()


def test_index_classifieur_depuis_le_corpus(donnees, tmp_path):
    from sous_axe_1_2_classification import construire_index as ci

    lignes = ci.construire()
    assert [ligne["doc_id"] for ligne in lignes][:2] == ["MNM-000001", "MNM-000002"]
    assert all(ligne["texte_source"] == "verite" and ligne["texte"] for ligne in lignes)
    cache = donnees / "caches"
    cache.mkdir()
    (cache / "textes_classification.json").write_text(json.dumps({"textes": {"MNM-000001": "texte  vu\npar la chaîne"}}))
    lignes = ci.construire()
    assert lignes[0]["texte"] == "texte vu par la chaîne" and lignes[0]["texte_source"] == "chaine"
    ci.ecrire(lignes, tmp_path / "index.csv")
    with open(tmp_path / "index.csv", encoding="utf-8") as f:
        assert next(csv.reader(f)) == ci.COLONNES


def test_index_refuse_une_page_modifiee(donnees):
    from sous_axe_1_2_classification import construire_index as ci

    (donnees / "corpus" / "pages" / "MNM-000004_p1.png").write_bytes(b"autre contenu")
    with pytest.raises(ValueError, match="empreinte"):
        ci.construire()


def test_yolo_depuis_le_corpus(donnees, tmp_path):
    sys.path.insert(0, str(DET))
    from contract_to_yolo import convert_corpus

    from commun.config import charger_configuration

    stats = convert_corpus(tmp_path / "yolo", copy=True)
    decoupage = json.loads((donnees / "corpus" / "splits" / "decoupage.json").read_text())
    memoires = {d.doc_id for d in c.charger_corpus() if d.label == "memoire"}
    assert stats["pages"]["val"] == len(memoires & set(decoupage["validation"]))
    assert stats["pages"]["train"] == len(memoires & set(decoupage["entrainement"]))
    noms = {p.stem for p in (tmp_path / "yolo" / "labels" / "train").glob("*.txt")}
    assert noms <= memoires and all(c.MOTIF_DOC_ID.match(n) for n in noms)
    assert charger_configuration().chemin("pages").is_dir()
    avec_fonds = convert_corpus(tmp_path / "yolo2", copy=True, fonds_autres=True)
    assert avec_fonds["pages"]["train"] == len(decoupage["entrainement"])


def test_branche_image_lit_le_corpus(donnees):
    pytest.importorskip("torch")
    from sous_axe_1_2_classification import branche_image_mobilenetv3 as ib

    tr, va = ib.rows_from_corpus()
    assert {r["pli"] for r in va} == {0} and 0 not in {r["pli"] for r in tr}
    assert all(c.MOTIF_DOC_ID.match(r["doc_id"]) for r in tr + va)


def test_validation_croisee_au_format_de_la_chaine(donnees, tmp_path):
    pytest.importorskip("torchvision")
    from sous_axe_1_2_classification import branche_image_mobilenetv3 as ib

    tr, va = ib.rows_from_corpus()
    resume = ib.cross_validate(tr + va, tmp_path / "cv", epochs=1, seeds=(11,), pretrained=False, log_fn=lambda *_: None)
    hors_pli = json.loads((tmp_path / "cv" / "hors_pli.json").read_text())[ib.NOM_CHAINE]["11"]
    assert set(hors_pli) == {r["doc_id"] for r in tr + va}
    assert all(0 <= s <= 1 for s in hors_pli.values())
    assert resume["img_size"] == [320, 224] and resume["test_scelle_utilise"] is False
    assert set(resume["par_graine"]["11"]["auc_par_pli"]) == {"0", "1", "2", "3", "4"}


def test_lots_nommes_et_plages():
    assert c.id_lot("exemples", 1) == "MNM-200001" and c.id_lot("lot60b", 7) == "MNM-202007"
    assert c.id_scan_simule(c.id_lot("lot60b", 7)) == "MNM-702007"
    assert [c.plage_de(i) for i in ("MNM-000001", "MNM-202007", "MNM-300001", "MNM-350001", "MNM-400001", "MNM-702007")] == [
        "corpus",
        "lots",
        "demo",
        "jouet",
        "reel",
        "scan",
    ]
    for faux in ((100, 1), (0, 1000), ("inconnu", 1)):
        with pytest.raises((ValueError, KeyError)):
            c.id_lot(*faux)
    with pytest.raises(ValueError):
        c.id_scan_simule("MNM-400001")  # pas de scan simulé d'un document réel


def test_registre_des_documents_reels(tmp_path):
    chemin = tmp_path / "prive" / "registre_identifiants.json"
    registre = c.RegistreIdentifiants(chemin)
    a, b = registre.identifiant("a" * 64), registre.identifiant("b" * 64)
    assert (a, b, registre.identifiant("a" * 64)) == ("MNM-400001", "MNM-400002", "MNM-400001")
    registre.enregistrer()
    relu = c.RegistreIdentifiants(chemin)
    assert relu.identifiant("c" * 64) == "MNM-400003" and relu.sha_de("MNM-400002") == "b" * 64
    with pytest.raises(ValueError):
        relu.identifiant("pas une empreinte")
    chemin.write_text(json.dumps({"identifiants": {"a" * 64: "MNM-000001"}}))
    with pytest.raises(ValueError, match="plage"):
        c.RegistreIdentifiants(chemin)


def test_exemples_et_lot_temoin_aux_identifiants_de_la_chaine():
    racine = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(racine / "sous_axe_1_1_corpus" / "generateurs" / "scans_synthetiques"))
    import controler_lot

    rapport = controler_lot.controler(racine / "sous_axe_1_1_corpus" / "exemples" / "couvertures", None)
    assert rapport["nb_documents"] == 6 and rapport["nb_erreurs"] == 0
    temoin = racine / "sous_axe_1_3_detection" / "format_yolo" / "lot_temoin"
    assert sorted(p.stem for p in (temoin / "images").iterdir()) == [f"MNM-20300{i}" for i in range(1, 6)]
    with open(racine / "resultats" / "1_1_corpus" / "correspondance_anciens_identifiants.csv", encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    assert all(c.MOTIF_DOC_ID.match(ligne["doc_id"]) for ligne in lignes)
    anciens = [ligne["ancien_identifiant"] for ligne in lignes]
    assert len(anciens) == len(set(anciens))
