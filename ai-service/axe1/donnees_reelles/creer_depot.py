"""Construit le dossier privé des vrais mémoires, sans doublons ni nom de personne (FOUODJI Prudencia).

Entrées : le dossier des fichiers collectés et ``typologie_v2.csv`` (produit par
``sous_axe_1_4_extraction/analyse_texte_natif.py``). Les originaux sont seulement copiés.

Sorties, dans le dossier privé :

- ``01_PDF_natifs``, ``02_PDF_scannes``, ``03_PDF_mixtes``, ``06_a_verifier`` : ``MNM-4XXXXX.pdf`` ;
- ``04_images/LOT-NNN`` et ``05_autres_documents`` ;
- ``index.csv`` : identifiant, chemin, catégorie, pages ;
- ``registre_identifiants.json`` : registre de la chaîne (même contenu, même identifiant), partagé avec
  ``donnees_reelles.inventaire`` ;
- ``correspondance_privee.csv`` : identifiant et nom d'origine, à ne partager avec personne.

Usage : ``python -m donnees_reelles.creer_depot --source <collecte> --typologie <typologie_v2.csv> --prive <dossier privé>``.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
from collections import Counter
from pathlib import Path

from commun.config import RACINE_AXE1
from commun.corpus import RegistreIdentifiants
from commun.hachage import sha256_fichier
from commun.journalisation import configurer_journal
from donnees_reelles.inventaire import FICHIER_REGISTRE

DOSSIERS_PDF = {
    "natif": "01_PDF_natifs",  # texte copiable
    "scan_pur": "02_PDF_scannes",  # images de pages : travail OCR
    "scan_avec_ocr": "02_PDF_scannes",  # scan avec une couche OCR : reste un scan
    "mixte_natif_scan": "03_PDF_mixtes",
    "non_identifie": "06_a_verifier",
}
A_VERIFIER = "06_a_verifier"
EXTENSIONS_TECHNIQUES = {".py", ".ini", ".tmp"}
journal = configurer_journal("creer_depot")


def chemin_long(chemin: Path) -> str:
    """Contourne la limite Windows des 260 caractères."""
    absolu = os.path.abspath(chemin)
    if os.name == "nt" and not absolu.startswith("\\\\?\\"):
        return "\\\\?\\" + absolu
    return absolu


def ordre_naturel(texte: str) -> list[tuple[int, int, str]]:
    """Trie page2 avant page10."""
    return [(0, int(x), "") if x.isdigit() else (1, 0, x.lower()) for x in re.split(r"(\d+)", texte) if x]


def copier(source: Path, cible: Path) -> None:
    os.makedirs(chemin_long(cible.parent), exist_ok=True)
    shutil.copy2(chemin_long(source), chemin_long(cible))


def motif_exclusion(ligne: dict[str, str], source: Path) -> str | None:
    """Raison d'écarter un fichier : doublon exact, introuvable, vide ou technique."""
    if ligne["statut_doublon"] != "unique":
        return "ignorés : doublons"
    if not os.path.exists(chemin_long(source)):
        return "ATTENTION : introuvables"
    if os.path.getsize(chemin_long(source)) == 0:
        return "ignorés : fichiers vides"
    if ligne["extension"].lower() in EXTENSIONS_TECHNIQUES or source.name.startswith("~$"):
        return "ignorés : fichiers techniques"
    return None


def _ecrire_csv(chemin: Path, colonnes: list[str], lignes: list[dict[str, str]]) -> None:
    with chemin.open("w", encoding="utf-8-sig", newline="") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=colonnes, delimiter=";")
        ecrivain.writeheader()
        ecrivain.writerows(lignes)


def creer(collecte: Path, typologie: Path, prive: Path) -> dict[str, int]:
    if prive.exists() and any(prive.iterdir()):
        raise FileExistsError(f"le dossier {prive} n'est pas vide")
    with typologie.open(encoding="utf-8-sig", newline="") as flux:
        lignes = sorted(csv.DictReader(flux, delimiter=";"), key=lambda ligne: ordre_naturel(ligne["fichier"]))
    prive.mkdir(parents=True, exist_ok=True)
    registre = RegistreIdentifiants(prive / FICHIER_REGISTRE)
    bilan: Counter[str] = Counter()
    lots: dict[str, str] = {}
    pages_par_lot: Counter[str] = Counter()
    index: list[dict[str, str]] = []
    correspondance: list[dict[str, str]] = []
    for ligne in lignes:
        source = collecte / ligne["fichier"].replace("\\", os.sep)
        exclusion = motif_exclusion(ligne, source)
        if exclusion:
            bilan[exclusion] += 1
            continue
        extension = ligne["extension"].lower()
        if extension == ".pdf":
            identifiant = registre.identifiant(sha256_fichier(source))
            relatif = Path(DOSSIERS_PDF.get(ligne["categorie"], A_VERIFIER)) / f"{identifiant}.pdf"
        elif ligne["categorie"] == "image_hors_pdf":  # les photos d'un même dossier forment un lot ordonné
            lot = lots.setdefault(str(source.parent), f"LOT-{len(lots) + 1:03d}")
            pages_par_lot[lot] += 1
            identifiant = f"{lot}_p{pages_par_lot[lot]:03d}"
            relatif = Path("04_images") / lot / f"{identifiant}{extension}"
        else:
            identifiant = f"AUTRE-{bilan['05_autres_documents'] + 1:03d}"
            relatif = Path("05_autres_documents") / f"{identifiant}{extension}"
        copier(source, prive / relatif)
        bilan[relatif.parts[0]] += 1
        index.append({"id": identifiant, "chemin": relatif.as_posix(), "categorie": ligne["categorie"], "pages": ligne.get("pages", "")})
        correspondance.append({"id": identifiant, "origine": ligne["fichier"]})
    registre.enregistrer()
    _ecrire_csv(prive / "index.csv", ["id", "chemin", "categorie", "pages"], index)
    _ecrire_csv(prive / "correspondance_privee.csv", ["id", "origine"], correspondance)
    return dict(sorted(bilan.items()))


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--source", type=Path, required=True)
    analyseur.add_argument("--typologie", type=Path, required=True)
    analyseur.add_argument("--prive", type=Path, required=True)
    arguments = analyseur.parse_args(argv)
    if RACINE_AXE1.parents[1] in arguments.prive.resolve().parents:
        raise SystemExit("refus : le dossier privé ne peut pas être dans le dépôt")
    for cle, nombre in creer(arguments.source, arguments.typologie, arguments.prive).items():
        journal.info("%-32s %5d", cle, nombre)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
