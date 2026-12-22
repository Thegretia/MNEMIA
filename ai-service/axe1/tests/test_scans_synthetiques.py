"""Tests du lot de scans synthétiques (sous-axe 1.1). Lancer : pytest tests/test_scans_synthetiques.py -q"""
import json
import shutil
import sys
from pathlib import Path

import pymupdf as fitz
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sous_axe_1_1_corpus" / "generateurs" / "scans_synthetiques"))
import generer_pdf_demo  # noqa: E402
import simuler_scans  # noqa: E402
import verifier_scans  # noqa: E402


@pytest.fixture()
def lot(tmp_path):
    src = tmp_path / "synthetique" / "pdf"
    sys.argv = ["x", "--out", str(src), "--n", "3", "--seed", "7"]
    generer_pdf_demo.main()
    out = tmp_path / "synthetique" / "scans"
    assert simuler_scans.main(["--sources", str(src), "--out", str(out),
                               "--annotations", str(src.parent / "annotations_sources.json")]) == 0
    return src, out


def test_rattachement_conforme(lot):
    src, out = lot
    r = verifier_scans.verifier(src, out)
    assert r["conforme"], r
    assert r["nb_scans"] == 3


def test_scan_sans_couche_texte(lot):
    _, out = lot
    for pdf in (out / "pdf").glob("*.pdf"):
        with fitz.open(pdf) as d:
            assert not any(p.get_text().strip() for p in d)


def test_falsification_detectee(lot):
    src, out = lot
    with open(out / "pdf" / "MNM-800002.pdf", "ab") as f:
        f.write(b"%modif")
    r = verifier_scans.verifier(src, out)
    assert not r["conforme"]
    assert any("empreinte du scan" in e for l in r["scans"] for e in l["erreurs"])


def test_orphelins_detectes(lot):
    src, out = lot
    shutil.copy(out / "pdf" / "MNM-800001.pdf", out / "pdf" / "INCONNU.pdf")
    shutil.copy(src / "MNM-300001.pdf", src / "MNM-300099.pdf")
    r = verifier_scans.verifier(src, out)
    assert any("hors manifeste" in g for g in r["erreurs_globales"])
    assert any("sans scan" in g for g in r["erreurs_globales"])


def test_garde_fou_n0(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    d = fitz.open()
    d.new_page().insert_text((72, 72), "Mémoire réel quelconque")
    d.save(src / "MNM-300001.pdf")
    out = tmp_path / "scans"
    assert simuler_scans.main(["--sources", str(src), "--out", str(out)]) == 2
    man = json.loads((out / "scans_manifest.json").read_text(encoding="utf-8"))
    assert man["nb_scans"] == 0 and man["refuses"][0]["doc_id"] == "MNM-300001"
    assert "N0" in man["refuses"][0]["erreur"]


def test_nom_hors_contrat_refuse(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    d = fitz.open()
    d.new_page().insert_text((72, 72), "DOCUMENT SYNTHETIQUE")
    d.save(src / "SYN_M_0001.pdf")
    out = tmp_path / "scans"
    assert simuler_scans.main(["--sources", str(src), "--out", str(out)]) == 2
    man = json.loads((out / "scans_manifest.json").read_text(encoding="utf-8"))
    assert "hors contrat" in man["refuses"][0]["erreur"]


def test_lot_tire_du_corpus_au_contrat(tmp_path, monkeypatch):
    from outils_corpus_mnm import creer_corpus

    from commun.contrats import valider

    racine = tmp_path / "donnees"
    creer_corpus(racine, n=10)
    monkeypatch.setenv("MNEMIA_AXE1_DONNEES", str(racine))
    out = tmp_path / "scans"
    assert simuler_scans.main(["--corpus", "--n", "3", "--out", str(out), "--seed", "4"]) == 0
    docs = json.loads((out / "manifest" / "documents.json").read_text(encoding="utf-8"))
    anns = json.loads((out / "manifest" / "annotations.json").read_text(encoding="utf-8"))
    valider(docs, "documents")
    valider(anns, "annotations")
    sources = json.loads((racine / "corpus" / "manifest" / "documents.json").read_text(encoding="utf-8"))
    groupes = {d["doc_id"]: d["groupe"] for d in sources["documents"]}
    for d in docs["documents"]:
        source = "MNM-" + f"{int(d['doc_id'][4:]) - 500000:06d}"
        assert d["groupe"] == groupes[source] and d["type_pdf"] == "scan"
        assert (out / d["pages"][0]["image"]).is_file()
    for a in anns["annotations"]:
        for b in a["boites"]:
            assert 0 <= b["x0"] < b["x1"] <= a["largeur"] and 0 <= b["y0"] < b["y1"] <= a["hauteur"]
    assert verifier_scans.verifier(racine / "corpus" / "pdf", out)["conforme"]


def test_parametres_reproductibles():
    assert simuler_scans.tirer_parametres(1, "A") == simuler_scans.tirer_parametres(1, "A")
    assert simuler_scans.tirer_parametres(1, "A") != simuler_scans.tirer_parametres(1, "B")


def test_boites_dans_la_page(lot):
    _, out = lot
    for a in json.loads((out / "annotations_scans.json").read_text(encoding="utf-8")):
        assert a["doc_id"] == "MNM-" + f"{int(a['doc_id_source'][4:]) + 500000:06d}"
        for b in a["boites"]:
            x, y, w, h = b["bbox"]
            assert x >= 0 and y >= 0 and w > 0 and h > 0
            assert x + w <= a["largeur"] and y + h <= a["hauteur"]
