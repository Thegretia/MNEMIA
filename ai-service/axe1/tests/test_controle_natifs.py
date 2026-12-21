"""Contrôle des transcriptions natives et construction du dossier privé (tâches J2 de FOUODJI Prudencia), sur PDF fictifs."""

from __future__ import annotations

import csv
from pathlib import Path

import pymupdf
import pytest

from commun.corpus import plage_de
from donnees_reelles import controle_natifs as cn
from donnees_reelles import creer_depot as cd

COUVERTURE = "Mémoire de fin d'études, diplôme d'ingénieur. Soutenu par ETUDIANT Fictif. Encadrant : Pr EXEMPLE. Année 2025"


def _pdf(chemin: Path, pages: list[str]) -> None:
    with pymupdf.open() as document:
        for texte in pages:
            document.new_page().insert_textbox(pymupdf.Rect(50, 50, 550, 700), texte)
        document.save(chemin)


def test_memoire_complet_sans_alerte() -> None:
    assert cn.indicateurs(COUVERTURE, 60, 0, False)["alertes"] == ""


def test_pdf_d_une_page_signale() -> None:
    assert cn.indicateurs(COUVERTURE, 1, 0, False)["alertes"] == "peu_de_pages"


def test_puces_de_mise_en_forme_sans_fausse_alerte() -> None:
    texte = COUVERTURE + "\n\uf0b7 premier point\n\uf0b7 second point\n"
    assert "police_mal_decodee" not in cn.indicateurs(texte, 60, 0, False)["alertes"]
    assert "police_mal_decodee" in cn.indicateurs(COUVERTURE + "\uf041\uf042\uf043\uf044 \uf045\uf046", 60, 0, False)["alertes"]
    assert "police_mal_decodee" in cn.indicateurs(COUVERTURE + "(cid:12)", 60, 0, False)["alertes"]


def test_nettoyage_conservateur() -> None:
    assert cn.nettoyer("La \ufb01nalité du traite-\nment  automatique") == "La finalité du traitement automatique"


def test_controle_d_un_dossier_sans_texte_dans_les_sorties(tmp_path: Path) -> None:
    source = tmp_path / "01_PDF_natifs"
    source.mkdir()
    _pdf(source / "MNM-400001.pdf", [COUVERTURE] * 4)
    _pdf(source / "MNM-400002.pdf", [COUVERTURE])
    (source / "MNM-400003.pdf").write_bytes(b"pas un PDF")
    resume = cn.controler(source, tmp_path / "controle_texte")
    assert resume["pdf_natifs"] == 3 and resume["pdf_illisibles"] == 1
    assert resume["alertes"]["peu_de_pages"]["pdf"] == 1
    assert "ETUDIANT" not in "".join(p.read_text(encoding="utf-8-sig") for p in (tmp_path / "controle_texte").iterdir())


def test_dossier_prive_refuse_dans_le_depot() -> None:
    with pytest.raises(SystemExit):
        cn.main(["--prive", str(cn.RACINE_AXE1 / "prive")])


def test_depot_prive_identifiants_de_la_chaine(tmp_path: Path) -> None:
    collecte = tmp_path / "collecte"
    collecte.mkdir()
    _pdf(collecte / "NOM Prenom.pdf", [COUVERTURE])
    (collecte / "photo2.jpg").write_bytes(b"a")
    (collecte / "photo10.jpg").write_bytes(b"b")
    (collecte / "vide.pdf").write_bytes(b"")
    typologie = tmp_path / "typologie_v2.csv"
    with typologie.open("w", encoding="utf-8", newline="") as flux:
        ecrivain = csv.writer(flux, delimiter=";")
        ecrivain.writerow(["fichier", "extension", "statut_doublon", "categorie", "pages"])
        ecrivain.writerow(["NOM Prenom.pdf", ".pdf", "unique", "natif", 1])
        ecrivain.writerow(["copie.pdf", ".pdf", "doublon", "natif", 1])
        ecrivain.writerow(["photo10.jpg", ".jpg", "unique", "image_hors_pdf", ""])
        ecrivain.writerow(["photo2.jpg", ".jpg", "unique", "image_hors_pdf", ""])
        ecrivain.writerow(["vide.pdf", ".pdf", "unique", "natif", 0])
    prive = tmp_path / "prive"
    bilan = cd.creer(collecte, typologie, prive)
    assert bilan == {"01_PDF_natifs": 1, "04_images": 2, "ignorés : doublons": 1, "ignorés : fichiers vides": 1}
    (pdf,) = (prive / "01_PDF_natifs").iterdir()
    assert plage_de(pdf.stem) == "reel"
    assert (prive / "04_images" / "LOT-001" / "LOT-001_p001.jpg").read_bytes() == b"a"
    assert "NOM" not in (prive / "index.csv").read_text(encoding="utf-8-sig")
    with pytest.raises(FileExistsError):
        cd.creer(collecte, typologie, prive)
