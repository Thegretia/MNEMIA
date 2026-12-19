"""Rend la page de garde de chaque PDF en image (300 dpi) et contrôle sa qualité.

Tâche J1 du sous-axe 1.1 de MENEHENOUE Cyrielle (16/12/2026). Converti le 18/12 depuis
l'export de son notebook Colab (lignes ``!pip`` et ``%%writefile`` retirées) : mêmes
règles, même sortie, sans pandas.

Identifiant : celui de la chaîne (MNM-XXXXXX), lu dans le nom du PDF ; l'image est nommée
<doc_id>_p<page>.jpg. Un nom sans identifiant garde son nom de fichier et reçoit l'alerte doc_id_hors_contrat.

Usage (depuis ai-service/axe1) :
    python -m sous_axe_1_1_corpus.generateurs.rendu_couvertures --src <dossier_pdf> --out <dossier_privé>

Règles :
- la page de garde est, parmi les 6 premières pages, celle qui porte le plus de mots
  typiques d'une couverture (``MOTS``) ; sans texte, la page 1 est rendue et signalée ;
- une page dont une image couvre plus de 80 % de la surface est dite « scanne » ;
- alertes : flou (laplacien < 100), sombre (luminosité < 90), quasi blanche, peu contrastée
  (écart type < 30), paysage à pivoter, couverture incertaine (score < 3).
"""

from __future__ import annotations

import argparse
import csv
import pathlib
from typing import Any

import cv2
import numpy as np
import pymupdf

from commun.corpus import doc_id_depuis_nom

MOTS = [
    "memoire",
    "mémoire",
    "université de douala",
    "ecole nationale",
    "polytechnique",
    "theme",
    "thème",
    "sujet",
    "encadr",
    "diplôme",
    "diplome",
    "année",
    "annee",
]
DPI, NB = 300, 6
COLONNES = ["doc_id", "fichier", "pages", "page_couverture", "type", "score", "nettete", "luminosite", "contraste", "alertes"]


def score(texte: str) -> int:
    minuscules = texte.lower()
    return sum(mot in minuscules for mot in MOTS)


def est_scan(page: pymupdf.Page) -> bool:
    surface = page.rect.width * page.rect.height
    for image in page.get_images(full=True):
        for rect in page.get_image_rects(image[0]):
            if rect.width * rect.height > 0.8 * surface:
                return True
    return False


def alertes_qualite(type_page: str, score_page: int, nettete: float, luminosite: float, contraste: float, paysage: bool) -> list[str]:
    alertes = []
    if type_page == "scan_sans_texte":
        alertes.append("OCR_requis_page_a_confirmer")
    elif score_page < 3:
        alertes.append("couverture_incertaine")
    if nettete < 100:
        alertes.append("flou")
    if luminosite < 90:
        alertes.append("sombre")
    if luminosite > 245 and contraste < 10:
        alertes.append("quasi_blanche")
    if contraste < 30:
        alertes.append("peu_contraste")
    if paysage:
        alertes.append("paysage_a_pivoter")
    return alertes


def rendre(pdf: pathlib.Path, out: pathlib.Path) -> dict[str, Any]:
    with pymupdf.open(pdf) as doc:
        n = min(NB, len(doc))
        textes = [doc[i].get_text() for i in range(n)]
        if sum(len(t.strip()) for t in textes) < 50:
            page, type_page, score_page = 0, "scan_sans_texte", 0
        else:
            scores = [score(t) for t in textes]
            page = int(np.argmax(scores))
            score_page = scores[page]
            type_page = "scanne" if est_scan(doc[page]) else "numerique"
        pix = doc[page].get_pixmap(matrix=pymupdf.Matrix(DPI / 72, DPI / 72), alpha=False)
        nb_pages = len(doc)
    image = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, 3)
    gris = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    nettete = float(cv2.Laplacian(gris, cv2.CV_64F).var())
    luminosite, contraste = float(gris.mean()), float(gris.std())
    alertes = alertes_qualite(type_page, score_page, nettete, luminosite, contraste, pix.w > pix.h)
    doc_id = doc_id_depuis_nom(pdf.name)
    if doc_id is None:
        alertes.append("doc_id_hors_contrat")
    nom = f"{doc_id or pdf.stem}_p{page + 1}.jpg"
    cv2.imwrite(str(out / nom), cv2.cvtColor(image, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
    return {
        "doc_id": doc_id or "",
        "fichier": pdf.name,
        "pages": nb_pages,
        "page_couverture": page + 1,
        "type": type_page,
        "score": score_page,
        "nettete": round(nettete),
        "luminosite": round(luminosite),
        "contraste": round(contraste),
        "alertes": ";".join(alertes) or "ok",
    }


def main(src: str | pathlib.Path, out: str | pathlib.Path) -> list[dict[str, Any]]:
    src, out = pathlib.Path(src), pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lignes: list[dict[str, Any]] = []
    for pdf in sorted(src.glob("*.pdf")):
        try:
            lignes.append(rendre(pdf, out))
        except Exception as erreur:  # un PDF fautif est consigné, le lot continue
            lignes.append({"doc_id": doc_id_depuis_nom(pdf.name) or "", "fichier": pdf.name, "alertes": f"ERREUR: {erreur}"})
    with open(out / "controle_qualite.csv", "w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=COLONNES, restval="")
        ecrivain.writeheader()
        ecrivain.writerows(lignes)
    for ligne in lignes:
        print(ligne)
    return lignes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rendu et contrôle qualité des pages de garde")
    parser.add_argument("--src", required=True, help="dossier contenant les PDF")
    parser.add_argument("--out", required=True, help="dossier de sortie (privé)")
    arguments = parser.parse_args()
    main(arguments.src, arguments.out)
