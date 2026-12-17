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
    with open(out / "pdf" / "SYN_M_0002_SCAN.pdf", "ab") as f:
        f.write(b"%modif")
    r = verifier_scans.verifier(src, out)
    assert not r["conforme"]
    assert any("empreinte du scan" in e for l in r["scans"] for e in l["erreurs"])


def test_orphelins_detectes(lot):
    src, out = lot
    shutil.copy(out / "pdf" / "SYN_M_0001_SCAN.pdf", out / "pdf" / "INCONNU_SCAN.pdf")
    shutil.copy(src / "SYN_M_0001.pdf", src / "SYN_M_0099.pdf")
    r = verifier_scans.verifier(src, out)
    assert any("hors manifeste" in g for g in r["erreurs_globales"])
    assert any("sans scan" in g for g in r["erreurs_globales"])


def test_garde_fou_n0(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    d = fitz.open()
    d.new_page().insert_text((72, 72), "Mémoire réel quelconque")
    d.save(src / "REEL_0001.pdf")
    out = tmp_path / "scans"
    assert simuler_scans.main(["--sources", str(src), "--out", str(out)]) == 2
    man = json.loads((out / "scans_manifest.json").read_text(encoding="utf-8"))
    assert man["nb_scans"] == 0 and man["refuses"][0]["doc_id"] == "REEL_0001"


def test_parametres_reproductibles():
    assert simuler_scans.tirer_parametres(1, "A") == simuler_scans.tirer_parametres(1, "A")
    assert simuler_scans.tirer_parametres(1, "A") != simuler_scans.tirer_parametres(1, "B")


def test_boites_dans_la_page(lot):
    _, out = lot
    for a in json.loads((out / "annotations_scans.json").read_text(encoding="utf-8")):
        assert a["doc_id"].endswith("_SCAN")
        for b in a["boites"]:
            x, y, w, h = b["bbox"]
            assert x >= 0 and y >= 0 and w > 0 and h > 0
            assert x + w <= a["largeur"] and y + h <= a["hauteur"]
