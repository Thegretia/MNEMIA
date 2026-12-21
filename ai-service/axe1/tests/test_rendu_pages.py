"""Tests de sous_axe_1_1_corpus/generateurs/rendu_pages.py sur des PDF synthétiques fabriqués à la volée."""
import csv

import pymupdf
from PIL import Image

from sous_axe_1_1_corpus.generateurs import rendu_pages as rp


def fabriquer_pdf(chemin, largeur_pt=595, hauteur_pt=842):
    doc = pymupdf.open()
    page = doc.new_page(width=largeur_pt, height=hauteur_pt)
    page.insert_text((72, 100), "DOCUMENT SYNTHETIQUE", fontsize=20)
    doc.save(chemin)


def lire(out):
    with open(out / "pages_index.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_page_normale_sans_alerte(tmp_path):
    fabriquer_pdf(tmp_path / "MNM-702001.pdf")
    rp.main(tmp_path, tmp_path / "out")
    ligne = lire(tmp_path / "out")[0]
    assert ligne["doc_id"] == "MNM-702001" and ligne["fichier"] == "MNM-702001.pdf"
    assert abs(int(ligne["largeur_px"]) - 1240) <= 1  # A4 à 150 dpi, 1 px d'arrondi toléré
    assert abs(int(ligne["hauteur_px"]) - 1754) <= 1
    assert ligne["alertes"] == "ok"
    assert (tmp_path / "out" / "MNM-702001_p1.png").exists()


def test_page_paysage_signalee(tmp_path):
    fabriquer_pdf(tmp_path / "MNM-702002.pdf", 842, 595)
    rp.main(tmp_path, tmp_path / "out")
    alertes = lire(tmp_path / "out")[0]["alertes"]
    assert "paysage" in alertes and "dimensions_" in alertes


def test_doc_id_absent_du_manifeste(tmp_path):
    fabriquer_pdf(tmp_path / "MNM-702003.pdf")
    manifeste = tmp_path / "m.csv"
    manifeste.write_text("doc_id\nMNM-000001\n", encoding="utf-8")
    rp.main(tmp_path, tmp_path / "out", manifest=manifeste)
    assert "doc_id_absent_du_manifeste" in lire(tmp_path / "out")[0]["alertes"]


def test_nom_hors_contrat_signale(tmp_path):
    fabriquer_pdf(tmp_path / "SYN-MEM-0001_SCAN.pdf")
    rp.main(tmp_path, tmp_path / "out")
    ligne = lire(tmp_path / "out")[0]
    assert ligne["doc_id"] == "" and ligne["alertes"] == "doc_id_hors_contrat"
    assert not list((tmp_path / "out").glob("*.png"))


def test_fichier_illisible_isole(tmp_path):
    (tmp_path / "MNM-702009.pdf").write_bytes(b"pas un pdf")
    fabriquer_pdf(tmp_path / "MNM-702003.pdf")
    rp.main(tmp_path, tmp_path / "out")
    lignes = {r["doc_id"]: r["alertes"] for r in lire(tmp_path / "out")}
    assert lignes["MNM-702009"].startswith("ERREUR")
    assert lignes["MNM-702003"] == "ok"


def test_reference_du_scan_par_identifiant_source(tmp_path):
    fabriquer_pdf(tmp_path / "MNM-702004.pdf")
    ref = tmp_path / "ref"
    ref.mkdir()
    Image.new("RGB", (1240, 1754), "white").save(ref / "MNM-202004.png")
    rp.main(tmp_path, tmp_path / "out", ref=ref)
    assert "image_source_absente" not in lire(tmp_path / "out")[0]["alertes"]
