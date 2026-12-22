"""Contrôle de l'extraction native et de l'ingestion (tâches J4 et J5 de MENEHENOUE Cyrielle), sur des fichiers fictifs."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pymupdf
import pytest
from PIL import Image

from commun.corpus import plage_de
from donnees_reelles import controle_ingestion as ci


def _collecte(dossier: Path) -> None:
    dossier.mkdir()
    with pymupdf.open() as natif:
        for _ in range(4):
            natif.new_page().insert_textbox(pymupdf.Rect(50, 50, 550, 700), "Mémoire de fin d'études, année 2025. " * 5)
        natif.save(dossier / "NOM Prenom.pdf")
    image = Image.new("RGB", (620, 877), "white")
    image.paste((0, 0, 0), (100, 100, 500, 140))
    image.save(dossier / "scan.pdf", "PDF", resolution=75)
    image.rotate(90, expand=True).save(dossier / "photo.png")
    (dossier / "casse.pdf").write_bytes(b"pas un PDF")


def test_bilan_reprise_et_confidentialite(tmp_path: Path) -> None:
    _collecte(tmp_path / "collecte")
    p = ci.Parametres([str(tmp_path / "collecte")], str(tmp_path / "prive" / "controle_ingestion"))
    bilan = ci.traiter(p)
    assert bilan["documents_traites"] == 4 and bilan["documents_en_echec"] == 1
    assert bilan["documents_par_type"] == {"natif": 1, "scanne": 1, "image": 1}
    assert bilan["j5_orientation"] == {"portrait": 4, "paysage": 1}
    sortie = tmp_path / "prive" / "controle_ingestion"
    publiable = json.dumps(json.loads((sortie / "bilan_chiffre.json").read_text(encoding="utf-8")))
    assert "NOM" not in publiable and "MNM-" not in publiable
    with (sortie / "docs.csv").open(encoding="utf-8") as flux:
        assert all(plage_de(ligne["doc_id"]) == "reel" for ligne in csv.DictReader(flux))
    assert ci.traiter(p)["documents_traites"] == 4  # reprise : rien n'est compté deux fois


@pytest.mark.parametrize(
    ("texte", "couverture", "attendu"),
    [("", 0.9, "scan_sans_texte"), ("", 0.0, "page_blanche_probable"), ("abc", 0.0, "tres_court"), ("(cid:1)" * 4, 0.0, "corrompu")],
)
def test_statut_du_texte(texte: str, couverture: float, attendu: str) -> None:
    assert ci.statut_texte(texte + " " * 5, couverture, ci.Parametres([], ""))["statut_texte"] == attendu


def test_dossier_prive_refuse_dans_le_depot(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        ci.main(["--entree", str(tmp_path), "--prive", str(ci.RACINE_AXE1 / "prive")])
