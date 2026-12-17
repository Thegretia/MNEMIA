"""Tests de scripts/rendu_pages.py sur des PDF synthétiques fabriqués à la volée."""
import csv
import pathlib
import sys

import pymupdf

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import rendu_pages as rp  # noqa: E402


def fabriquer_pdf(chemin, largeur_pt=595, hauteur_pt=842):
    doc = pymupdf.open()
    page = doc.new_page(width=largeur_pt, height=hauteur_pt)
    page.insert_text((72, 100), "DOCUMENT SYNTHETIQUE", fontsize=20)
    doc.save(chemin)


def lire(out):
    with open(out / "pages_index.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_page_normale_sans_alerte(tmp_path):
    fabriquer_pdf(tmp_path / "SYN-MEM-0001_SCAN.pdf")
    rp.main(tmp_path, tmp_path / "out")
    ligne = lire(tmp_path / "out")[0]
    assert ligne["id_synthetique"] == "SYN-MEM-0001"
    assert ligne["document_id"] == rp.document_id(tmp_path / "SYN-MEM-0001_SCAN.pdf")
    assert ligne["document_id"].startswith("DOC-") and len(ligne["document_id"]) == 20
    assert abs(int(ligne["largeur_px"]) - 1240) <= 1  # A4 à 150 dpi, 1 px d'arrondi toléré
    assert abs(int(ligne["hauteur_px"]) - 1754) <= 1
    assert ligne["alertes"] == "ok"
    assert (tmp_path / "out" / f'{ligne["document_id"]}_p1.png').exists()


def test_page_paysage_signalee(tmp_path):
    fabriquer_pdf(tmp_path / "SYN-MEM-0002_SCAN.pdf", 842, 595)
    rp.main(tmp_path, tmp_path / "out")
    alertes = lire(tmp_path / "out")[0]["alertes"]
    assert "paysage" in alertes and "dimensions_" in alertes


def test_doc_id_absent_du_manifeste(tmp_path):
    fabriquer_pdf(tmp_path / "INCONNU_SCAN.pdf")
    manifeste = tmp_path / "m.csv"
    manifeste.write_text("document_id\nDOC-0000000000000000\n", encoding="utf-8")
    rp.main(tmp_path, tmp_path / "out", manifest=manifeste)
    assert "document_id_absent_du_manifeste" in lire(tmp_path / "out")[0]["alertes"]


def test_fichier_illisible_isole(tmp_path):
    (tmp_path / "CASSE_SCAN.pdf").write_bytes(b"pas un pdf")
    fabriquer_pdf(tmp_path / "SYN-MEM-0003_SCAN.pdf")
    rp.main(tmp_path, tmp_path / "out")
    lignes = {r["id_synthetique"]: r["alertes"] for r in lire(tmp_path / "out")}
    assert lignes["CASSE"].startswith("ERREUR")
    assert lignes["SYN-MEM-0003"] == "ok"
