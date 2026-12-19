"""Tests de sous_axe_1_2_classification/pipeline_image.py"""

import csv

import numpy as np
import pymupdf
import pytest
from PIL import Image

from sous_axe_1_2_classification import pipeline_image as pi


def fabriquer_png(chemin, taille=(620, 877), couleur=(255, 255, 255)):
    image = Image.new("RGB", taille, couleur)
    for x in range(40, taille[0] - 40, 6):  # lignes noires = « texte » factice
        for y in range(100, 160):
            image.putpixel((x, y), (0, 0, 0))
    image.save(chemin)
    return chemin


def fabriquer_pdf(chemin):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 100), "MEMOIRE DE FIN D'ETUDES", fontsize=22)
    doc.save(chemin)
    return chemin


def test_forme_type_et_valeurs(tmp_path):
    t = pi.preparer_image(fabriquer_png(tmp_path / "a.png"))
    assert t.shape == (3, 224, 224)
    assert t.dtype == np.float32
    assert np.isfinite(t).all()
    assert pi.controler(t) == []


def test_pdf_et_image_donnent_la_meme_forme(tmp_path):
    t = pi.preparer_image(fabriquer_pdf(tmp_path / "a.pdf"))
    assert t.shape == (3, 224, 224)


def test_letterbox_garde_le_ratio_et_blanc_aux_marges(tmp_path):
    image = Image.open(fabriquer_png(tmp_path / "a.png", (400, 800)))
    carre = pi.redimensionner(image, mode="letterbox")
    assert carre.size == (224, 224)
    assert carre.getpixel((2, 100)) == (255, 255, 255)  # marge gauche blanche
    zone = np.asarray(carre)[:, 56:168]  # zone utile : 112 px de large
    assert zone.min() < 255  # le « texte » est dans la zone utile


def test_stretch_remplit_tout_le_carre(tmp_path):
    image = Image.new("RGB", (400, 800), (0, 0, 0))
    carre = pi.redimensionner(image, mode="stretch")
    assert np.asarray(carre).max() == 0  # aucune marge blanche


def test_normalisation_imagenet(tmp_path):
    blanc = Image.new("RGB", (224, 224), (255, 255, 255))
    t = pi.normaliser(blanc)
    attendu = (1.0 - pi.MOYENNE) / pi.ECART_TYPE
    assert np.allclose(t[:, 0, 0], attendu, atol=1e-5)


def test_determinisme(tmp_path):
    chemin = fabriquer_png(tmp_path / "a.png")
    assert np.array_equal(pi.preparer_image(chemin), pi.preparer_image(chemin))


def test_gris_et_rgba_acceptes(tmp_path):
    gris = Image.new("L", (300, 400), 128)
    rgba = Image.new("RGBA", (300, 400), (255, 0, 0, 0))  # transparent
    assert pi.normaliser(pi.redimensionner(pi.en_rvb(gris))).shape == (3, 224, 224)
    blanc = pi.en_rvb(rgba)
    assert blanc.getpixel((10, 10)) == (255, 255, 255)


def test_page_blanche_signalee():
    t = pi.normaliser(Image.new("RGB", (224, 224), (255, 255, 255)))
    assert "page_quasi_uniforme" in pi.controler(t)


def test_mode_inconnu():
    with pytest.raises(ValueError):
        pi.redimensionner(Image.new("RGB", (10, 10)), mode="zoom")


def test_page_inexistante(tmp_path):
    with pytest.raises(ValueError):
        pi.charger_page(fabriquer_pdf(tmp_path / "a.pdf"), page=5)


def test_dossier_isole_le_fichier_casse(tmp_path):
    src, out = tmp_path / "src", tmp_path / "out"
    src.mkdir()
    fabriquer_png(src / "MNM-000001_p1.png")
    (src / "MNM-000002.pdf").write_bytes(b"pas un pdf")
    pi.traiter_dossier(src, out)
    with open(out / "index_images_224.csv", newline="", encoding="utf-8") as f:
        lignes = {r["fichier"]: r for r in csv.DictReader(f)}
    assert lignes["MNM-000001_p1.png"]["alertes"] == "ok"
    assert lignes["MNM-000001_p1.png"]["doc_id"] == "MNM-000001"
    assert lignes["MNM-000002.pdf"]["alertes"].startswith("ERREUR")


def test_nom_hors_contrat_signale(tmp_path):
    src, out = tmp_path / "src", tmp_path / "out"
    src.mkdir()
    fabriquer_png(src / "DOC-0123456789abcdef.png")
    pi.traiter_dossier(src, out)
    with open(out / "index_images_224.csv", newline="", encoding="utf-8") as f:
        ligne = next(csv.DictReader(f))
    assert ligne["doc_id"] == "" and "doc_id_hors_contrat" in ligne["alertes"]


def test_doc_id_absent_du_manifeste(tmp_path):
    src, out = tmp_path / "src", tmp_path / "out"
    src.mkdir()
    fabriquer_png(src / "MNM-000001.png")
    manifeste = tmp_path / "m.csv"
    manifeste.write_text("doc_id\nMNM-000099\n", encoding="utf-8")
    pi.traiter_dossier(src, out, manifest=manifeste)
    with open(out / "index_images_224.csv", newline="", encoding="utf-8") as f:
        assert "doc_id_absent_du_manifeste" in next(csv.DictReader(f))["alertes"]


def test_corpus_de_la_chaine_en_portrait(tmp_path, monkeypatch):
    from outils_corpus_mnm import creer_corpus

    creer_corpus(tmp_path / "d", n=6)
    monkeypatch.setenv("MNEMIA_AXE1_DONNEES", str(tmp_path / "d"))
    lignes = pi.traiter_corpus(tmp_path / "out", taille=pi.FORME_PORTRAIT)
    assert [ligne["doc_id"] for ligne in lignes] == [f"MNM-{i:06d}" for i in range(1, 7)]
    assert all(ligne["forme"] == "3x320x224" and ligne["alertes"] == "ok" for ligne in lignes)
    assert {ligne["split"] for ligne in lignes} == {"entrainement", "validation"}
    assert (tmp_path / "out" / "index_images_320x224.csv").is_file()


def test_letterbox_portrait_sans_deformation():
    image = Image.new("RGB", (1241, 1755), (0, 0, 0))
    cible = pi.redimensionner(image, taille=pi.FORME_PORTRAIT, mode="letterbox")
    assert cible.size == (224, 320)
    assert pi.controler(pi.normaliser(Image.new("RGB", (224, 320), (9, 9, 9))), pi.FORME_PORTRAIT) == ["page_quasi_uniforme"]


def test_stretch_identique_a_la_branche_entrainee(tmp_path):
    """Le mode par défaut reproduit la transformation d'évaluation de branche_image_mobilenetv3."""
    pytest.importorskip("torchvision")
    from sous_axe_1_2_classification.branche_image_mobilenetv3 import make_transforms

    image = pi.en_rvb(Image.open(fabriquer_png(tmp_path / "a.png")))
    attendu = make_transforms(False)(image).numpy()
    assert pi.MODE_DEFAUT == "stretch"
    assert np.allclose(pi.normaliser(pi.redimensionner(image)), attendu, atol=1e-4)
