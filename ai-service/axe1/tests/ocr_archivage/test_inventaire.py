from dataclasses import replace
from pathlib import Path

from reportlab.pdfgen import canvas

from sous_axe_1_4_extraction.ocr_archivage.configuration import charger_configuration
from sous_axe_1_4_extraction.ocr_archivage.inventaire import (
    ecrire_csv,
    empreinte_sha256,
    inventorier_dossier,
)

from .conftest import dessiner_page


def _creer_pdf_texte(chemin: Path) -> None:
    page = canvas.Canvas(str(chemin))
    page.drawString(72, 700, "Memoire de fin d'etudes : exemple de couche de texte numerique")
    page.save()


def test_pdf_numerique_a_une_couche_de_texte(tmp_path: Path, configuration) -> None:
    _creer_pdf_texte(tmp_path / "numerique.pdf")
    lignes = inventorier_dossier(tmp_path, configuration)
    assert len(lignes) == 1
    assert lignes[0].couche_texte
    assert lignes[0].nombre_images == 0


def test_pdf_de_scan_n_a_pas_de_couche_de_texte(tmp_path: Path, configuration) -> None:
    dessiner_page().save(tmp_path / "scan.pdf", resolution=150)
    lignes = inventorier_dossier(tmp_path, configuration)
    assert not lignes[0].couche_texte
    assert lignes[0].nombre_images == 1
    assert lignes[0].resolution_estimee_dpi > 0


def test_image_inventoriee_comme_une_page(tmp_path: Path, configuration) -> None:
    dessiner_page().save(tmp_path / "photo.jpg")
    lignes = inventorier_dossier(tmp_path, configuration)
    assert lignes[0].type_fichier == "image"
    assert lignes[0].numero_page == 1


def test_noms_exclus_par_defaut_et_inclus_sur_demande(tmp_path: Path, configuration) -> None:
    dessiner_page().save(tmp_path / "L001.jpg")
    assert inventorier_dossier(tmp_path, configuration)[0].nom_fichier == ""
    avec_noms = replace(configuration, inclure_noms_fichiers=True)
    assert inventorier_dossier(tmp_path, avec_noms)[0].nom_fichier == "L001.jpg"


def test_empreinte_stable_et_csv_ecrit(tmp_path: Path, configuration) -> None:
    dessiner_page().save(tmp_path / "L002.png")
    assert empreinte_sha256(tmp_path / "L002.png") == empreinte_sha256(tmp_path / "L002.png")
    sortie = tmp_path / "inventaire.csv"
    ecrire_csv(inventorier_dossier(tmp_path, configuration), sortie)
    assert sortie.read_text(encoding="utf-8").startswith("empreinte_fichier")


def test_configuration_de_depot_lisible() -> None:
    racine = Path(__file__).resolve().parents[2]  # ai-service/axe1
    assert charger_configuration(racine / "configs" / "ocr_archivage.yaml").graine == 42
