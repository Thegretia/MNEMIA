"""Version v1.1.0 : poids YOLO privés, lecture par colonnes, contrôle du catalogue, inscription au registre, évaluation réelle."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image
from reportlab.pdfgen import canvas

from commun.config import charger_configuration
from commun.contrats import COLONNES_CATALOGUE
from commun.hachage import sha256_fichier
from commun.images import image_en_pdf, lister_entrees
from donnees_reelles.evaluation import evaluer, forme_comparable
from integration_recette import pipeline
from integration_recette.boucle_controlee.gerer_registre import inscrire_publiee, promouvoir_initiale
from integration_recette.boucle_controlee.registre import lire
from integration_recette.reference_recette import poids_attendus
from integration_recette.version_publiee import fichiers_de_poids, lire_manifeste, verifier
from sous_axe_1_1_corpus.scan import rendre_pages
from sous_axe_1_3_detection.detecteurs import HeuristiqueMiseEnPage
from sous_axe_1_3_detection.regles_couverture_reelle import DetecteurCombine
from sous_axe_1_4_extraction.extraire import ParametresExtraction, extraire_natif, extraire_ocr


@pytest.fixture
def donnees(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("MNEMIA_AXE1_DONNEES", str(tmp_path))
    return tmp_path


def test_manifeste_v110(donnees: Path) -> None:
    entree = verifier("v1.1.0")
    reference = lire_manifeste("v1.0.0")
    assert entree["composants"]["classification"] == reference["composants"]["classification"]
    # Les poids appris sur de vraies pages ne sont pas des fichiers publiés : seule leur empreinte l'est.
    assert all("detection" not in f for f in fichiers_de_poids(entree["composants"]))
    assert entree["composants"]["detection"]["yolo"]["taille_image"] == 960


def test_chargement_sans_poids_prives_puis_empreinte_fausse(donnees: Path) -> None:
    config = charger_configuration()
    modeles = pipeline.charger_version(config, "v1.1.0", "publiee")
    assert isinstance(modeles.detecteur, DetecteurCombine) and modeles.detecteur.yolo is None
    assert modeles.extraction.regles == "reelles"
    poids = config.chemin("modeles") / lire_manifeste("v1.1.0")["composants"]["detection"]["yolo"]["poids"]
    poids.parent.mkdir(parents=True)
    poids.write_bytes(b"autre modele")
    with pytest.raises(RuntimeError, match="empreinte"):
        pipeline.charger_version(config, "v1.1.0", "publiee")


def test_v100_reste_la_version_de_la_recette(donnees: Path) -> None:
    config = charger_configuration()
    modeles = pipeline.charger_version(config, "v" + config.section("projet")["version_recette"])
    assert modeles.version == "v1.0.0" and not modeles.numerotation_automatique and type(modeles.detecteur) is HeuristiqueMiseEnPage
    assert modeles.extraction.regles == "figees"


def test_inscription_puis_promotion_nominative(donnees: Path) -> None:
    config = charger_configuration()
    chemin = config.chemin_boucle("registre")
    copies = inscrire_publiee(chemin, "v1.0.0", config.chemin("modeles"))
    attendus = poids_attendus("v1.0.0")
    assert sorted(copies) == list(attendus)
    assert all(sha256_fichier(config.chemin("modeles") / f) == sha for f, sha in attendus.items())
    assert lire(chemin)["actif"] is None and lire(chemin)["versions"]["v1.0.0"]["statut"] == "candidat"
    with pytest.raises(PermissionError):
        promouvoir_initiale(chemin, "v1.0.0", " ")


def _pdf_deux_colonnes(chemin: Path) -> None:
    c = canvas.Canvas(str(chemin), pagesize=(595, 842))
    lignes = ((200, "Pr. EPSILON Zeta", "M. GAMMA Delta"), (185, "Chargé de cours", "Responsable"), (165, "Dr. ETA Theta", ""))
    for y, gauche, droite in lignes:
        c.drawString(80, y, gauche)
        c.drawString(360, y, droite)
    c.save()


def test_encadrants_sur_deux_colonnes_dans_un_pdf(tmp_path: Path) -> None:
    pdf = tmp_path / "MNM-350001.pdf"
    _pdf_deux_colonnes(pdf)
    e = 150 / 72
    zone = {"classe": "ENCADRANTS", "x0": 70 * e, "y0": (842 - 220) * e, "x1": 560 * e, "y1": (842 - 155) * e}
    valeurs = {
        r: extraire_natif(pdf, [zone], ParametresExtraction(150, 200, 0.0, "fond", 10, r))["encadrants"]["valeur"]
        for r in ("figees", "reelles")
    }
    assert valeurs["reelles"] == ["EPSILON Zeta", "ETA Theta", "GAMMA Delta"]
    assert valeurs["figees"][0] == "EPSILON Zeta M. GAMMA Delta"


def test_crop_vide_part_en_verification(tmp_path: Path) -> None:
    pdf = tmp_path / "MNM-350001.pdf"
    _pdf_deux_colonnes(pdf)

    class Moteur:
        nom = "interdit"

        def reconnaitre(self, image: np.ndarray) -> Any:
            raise AssertionError("un crop vide ne doit pas passer à l'OCR")

    zone = {"classe": "THEME", "x0": 100, "y0": 100, "x1": 900, "y1": 300}
    champs = extraire_ocr(pdf, [zone], Moteur(), ParametresExtraction(150, 200, 0.0, "fond", 10, "reelles"))
    assert champs["theme"] == {"valeur": "", "brut": "", "confiance": 0.0}


def test_controle_du_catalogue(tmp_path: Path) -> None:
    chemin = tmp_path / "catalogue.csv"
    with chemin.open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=COLONNES_CATALOGUE)
        ecrivain.writeheader()
        ecrivain.writerow(dict.fromkeys(COLONNES_CATALOGUE, "x"))
        ecrivain.writerow(dict.fromkeys(COLONNES_CATALOGUE, "x"))
    assert any("double" in e for e in pipeline.controler_catalogue(chemin, 2))
    assert any("attendus" in e for e in pipeline.controler_catalogue(chemin, 3))


def test_evaluation_reelle_sur_une_meme_convention() -> None:
    assert forme_comparable("annee", "2023-2024") == forme_comparable("annee", "2024") == "2024"
    encadrants = ["EPSILON Zeta", "ETA Theta"]
    assert forme_comparable("encadrants", ["Pr ETA Theta", "Dr EPSILON Zeta"]) == encadrants
    assert forme_comparable("auteurs", ["alpha"]) == ["alpha"]
    champs = ["theme", "encadrants", "annee"]
    annotation = {
        "doc_id": "MNM-400001",
        "est_memoire": "oui",
        "theme": "Étude",
        "encadrants": "Pr ETA Theta ; Dr EPSILON Zeta",
        "annee": "2023-2024",
    }
    valeurs: dict[str, Any] = {"theme": "Étude", "encadrants": encadrants, "annee": "2024"}
    prediction = {
        "prediction": {"classification": {"label_predit": "memoire"}},
        "extraction": {"champs": {c: {"valeur": v} for c, v in valeurs.items()}},
    }
    bilan = evaluer([annotation], {"MNM-400001": prediction}, champs, 0)
    assert bilan["exactitude_globale"]["valeur"] == 1.0 and bilan["exactitude_stricte"] == pytest.approx(1 / 3)


def test_image_en_entree(tmp_path: Path) -> None:
    photo = Image.new("RGB", (1754, 1241), "white")
    photo.paste("black", (100, 100, 300, 200))
    exif = photo.getexif()
    exif[0x0112] = 6  # photo prise téléphone tourné : à redresser de 90°
    photo.save(tmp_path / "MNM-350001.jpg", exif=exif)
    Image.new("RGBA", (600, 800), (0, 0, 0, 0)).save(tmp_path / "MNM-350002.png")
    (tmp_path / "notes.txt").write_text("x")
    entrees = lister_entrees(tmp_path)
    assert [p.name for p in entrees] == ["MNM-350001.jpg", "MNM-350002.png"]
    page = rendre_pages(image_en_pdf(entrees[0], tmp_path / "a.pdf"), 150)[0]
    assert abs(page.width - 1240) <= 2 and page.height > page.width
    assert np.asarray(rendre_pages(image_en_pdf(entrees[1], tmp_path / "b.pdf"), 50)[0]).min() > 250
