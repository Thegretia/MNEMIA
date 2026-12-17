"""Typologie des documents inventoriés : numérique, scanné ou mixte, doublons et lisibilité.

Usage (depuis ai-service/axe1), après l'inventaire :
    python -m sous_axe_1_1_corpus.manifeste.typologie --entree <dossier> --manifeste manifest.csv \
        --sortie <dossier privé> [--bilan bilan_typologie.json]

Sorties (dans ``--sortie``, à garder hors du dépôt car elles contiennent les chemins) :
- ``typologie.csv`` : une ligne par fichier du manifeste ;
- ``anomalies.csv`` : une ligne par anomalie relevée (document_id, chemin, code, détail).
Le bilan ``--bilan`` ne contient que des effectifs : il peut être commité.

Quasi-copies : même texte du corps à 5 % près (distance Indel sur les pages 3 et suivantes,
nombre de pages à 10 % près) ou même image de première page (dHash) à nombre de pages égal.

Règles par page (au plus ``PAGES_MAX`` pages réparties sur le document) :
- page « scan » : les images couvrent au moins ``COUVERTURE_SCAN`` de la page ;
  elle est dite « scan_ocr » si elle porte aussi au moins ``CARACTERES_OCR`` caractères ;
- page « texte » : moins d'images, au moins ``CARACTERES_TEXTE`` caractères ;
- page « vide » : ni l'un ni l'autre.
Un document est « scanne » si au moins 90 % de ses pages non vides sont des scans,
« numerique » si au plus 10 % le sont, « mixte » sinon.

La première page seule ne suffit pas : une couverture Word posée sur une image pleine
page porte quelques caractères et passerait pour numérique alors qu'il s'agit d'une image.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pymupdf
from PIL import Image
from rapidfuzz.distance import Indel

from commun.pretraitement_image import nettete_laplacien

PAGES_MAX = 20
COUVERTURE_SCAN = 0.5
CARACTERES_TEXTE = 20
CARACTERES_OCR = 200
PART_SCAN_SCANNE = 0.9
PART_SCAN_NUMERIQUE = 0.1
DPI_RENDU = 100
DPI_MIN = 150
NETTETE_MIN = 100.0
CONTRASTE_MIN = 30.0
SEUIL_QUASI_TEXTE = 0.05
SEUIL_QUASI_DHASH = 0.08
MOTS_COUVERTURE = ("couverture", "page de garde", "pagegarde", "page garde", "cover", "1ere", "premiere")

COLONNES_TYPOLOGIE = [
    "document_id",
    "chemin_relatif",
    "format",
    "nb_pages",
    "pages_analysees",
    "type_document",
    "part_pages_scan",
    "caracteres_par_page",
    "couverture_image_moy",
    "dpi_min",
    "nettete",
    "contraste",
    "lisibilite",
    "motifs_lisibilite",
    "groupe_doublon",
    "quasi_doublon_de",
]
COLONNES_ANOMALIES = ["document_id", "chemin_relatif", "code", "detail"]
FORMATS = {".pdf": "pdf", ".jpg": "image", ".jpeg": "image", ".png": "image"}


def normaliser_texte(texte: str) -> str:
    sans_accents = unicodedata.normalize("NFKD", texte.lower())
    sans_accents = "".join(c for c in sans_accents if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sans_accents).split())


def classer_page(caracteres: int, couverture: float) -> str:
    if couverture >= COUVERTURE_SCAN:
        return "scan_ocr" if caracteres >= CARACTERES_OCR else "scan"
    return "texte" if caracteres >= CARACTERES_TEXTE else "vide"


def classer_document(categories: list[str]) -> tuple[str, float]:
    """Retourne le type du document et la part de pages scannées parmi les pages non vides."""
    utiles = [c for c in categories if c != "vide"]
    if not utiles:
        return "vide", 0.0
    part = sum(c.startswith("scan") for c in utiles) / len(utiles)
    if part >= PART_SCAN_SCANNE:
        return "scanne", part
    if part <= PART_SCAN_NUMERIQUE:
        return "numerique", part
    return "mixte", part


def pages_echantillon(nb_pages: int, maximum: int = PAGES_MAX) -> list[int]:
    """Indices de pages répartis sur tout le document, première page comprise."""
    if nb_pages <= maximum:
        return list(range(nb_pages))
    return sorted({round(i * (nb_pages - 1) / (maximum - 1)) for i in range(maximum)})


def couverture_images(page: pymupdf.Page) -> tuple[float, float | None]:
    """Part de la page couverte par des images (bornée à 1) et plus faible résolution en dpi."""
    surface = page.rect.width * page.rect.height or 1.0
    total, dpi_min = 0.0, None
    for info in page.get_image_info():
        boite = pymupdf.Rect(info["bbox"]) & page.rect
        if boite.is_empty:
            continue
        total += boite.width * boite.height
        if boite.width > 0 and info.get("width"):
            dpi = info["width"] / (boite.width / 72)
            dpi_min = dpi if dpi_min is None else min(dpi_min, dpi)
    return min(1.0, total / surface), dpi_min


def gris_page(page: pymupdf.Page) -> np.ndarray:
    pix = page.get_pixmap(dpi=DPI_RENDU, colorspace=pymupdf.csGRAY)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)


def dhash(gris: np.ndarray, cote: int = 16) -> np.ndarray:
    image = Image.fromarray(gris).resize((cote + 1, cote), Image.Resampling.LANCZOS)
    pixels = np.asarray(image, dtype=np.int16)
    return (pixels[:, 1:] > pixels[:, :-1]).flatten()


def qualite_image(gris: np.ndarray) -> tuple[float, float]:
    return round(nettete_laplacien(gris), 1), round(float(gris.std()), 1)


def analyser_pdf(chemin: Path) -> dict[str, Any]:
    with pymupdf.open(chemin) as doc:
        indices = pages_echantillon(doc.page_count)
        categories, caracteres, couvertures, dpis, textes = [], [], [], [], []
        # Signature de contenu : pages du corps (hors couverture et dédicace) quand il y en a.
        pages_signature = [i for i in indices if i >= 2][:5] if len(indices) > 4 else indices
        for i in indices:
            page = doc[i]
            texte = page.get_text()
            couverture, dpi = couverture_images(page)
            n = len(texte.strip())
            categories.append(classer_page(n, couverture))
            caracteres.append(n)
            couvertures.append(couverture)
            if dpi is not None and couverture >= COUVERTURE_SCAN:
                dpis.append(dpi)
            if n >= CARACTERES_TEXTE and i in pages_signature:
                textes.append(texte)
        type_document, part = classer_document(categories)
        premiere_scan = next((i for i, c in zip(indices, categories, strict=True) if c.startswith("scan")), indices[0])
        gris = gris_page(doc[premiere_scan])
        nettete, contraste = qualite_image(gris)
        return {
            "nb_pages": doc.page_count,
            "pages_analysees": len(indices),
            "type_document": type_document,
            "part_pages_scan": round(part, 3),
            "caracteres_par_page": round(float(np.mean(caracteres)), 1),
            "couverture_image_moy": round(float(np.mean(couvertures)), 3),
            "dpi_min": round(min(dpis)) if dpis else "",
            "nettete": nettete,
            "contraste": contraste,
            "est_scan": type_document in {"scanne", "mixte"},
            "signature_texte": normaliser_texte(" ".join(textes))[:3000],
            "dhash": dhash(gris_page(doc[0])),
        }


def analyser_image(chemin: Path) -> dict[str, Any]:
    with Image.open(chemin) as image:
        gris = np.asarray(image.convert("L"))
        dpi_info = image.info.get("dpi")
    nettete, contraste = qualite_image(gris)
    reduit = np.asarray(Image.fromarray(gris).resize((max(1, gris.shape[1] // 4), max(1, gris.shape[0] // 4))))
    return {
        "nb_pages": 1,
        "pages_analysees": 1,
        "type_document": "image",
        "part_pages_scan": 1.0,
        "caracteres_par_page": 0,
        "couverture_image_moy": 1.0,
        "dpi_min": round(dpi_info[0]) if dpi_info and dpi_info[0] > 1 else "",
        "nettete": nettete,
        "contraste": contraste,
        "est_scan": True,
        "signature_texte": "",
        "dhash": dhash(reduit),
    }


def motifs_lisibilite(analyse: dict[str, Any]) -> list[str]:
    motifs = []
    if analyse["type_document"] == "vide":
        motifs.append("aucun_contenu")
    if not analyse["est_scan"]:
        return motifs
    if analyse["dpi_min"] != "" and analyse["dpi_min"] < DPI_MIN:
        motifs.append("resolution_faible")
    if analyse["nettete"] < NETTETE_MIN:
        motifs.append("flou")
    if analyse["contraste"] < CONTRASTE_MIN:
        motifs.append("contraste_faible")
    return motifs


def nom_de_couverture(nom: str) -> bool:
    simple = normaliser_texte(Path(nom).stem)
    return any(mot in simple for mot in MOTS_COUVERTURE)


def quasi_doublons(analyses: dict[str, dict[str, Any]]) -> dict[str, set[str]]:
    """Paires de documents distincts mais presque identiques (texte ou image de la première page)."""
    liens: dict[str, set[str]] = defaultdict(set)
    ids = sorted(analyses)
    for i, a in enumerate(ids):
        for b in ids[i + 1 :]:
            x, y = analyses[a], analyses[b]
            ecart_pages = abs(x["nb_pages"] - y["nb_pages"]) <= max(2, round(0.1 * max(x["nb_pages"], y["nb_pages"])))
            meme_texte = (
                ecart_pages
                and len(x["signature_texte"]) >= 200
                and len(y["signature_texte"]) >= 200
                and Indel.normalized_distance(x["signature_texte"], y["signature_texte"]) <= SEUIL_QUASI_TEXTE
            )
            meme_image = (
                x["nb_pages"] == y["nb_pages"]
                and float(np.mean(x["dhash"] != y["dhash"])) <= SEUIL_QUASI_DHASH
                and (x["signature_texte"] == "") == (y["signature_texte"] == "")
            )
            if meme_texte or meme_image:
                liens[a].add(b)
                liens[b].add(a)
    return liens


def lire_manifeste(chemin: Path) -> list[dict[str, str]]:
    with open(chemin, newline="", encoding="utf-8-sig") as flux:
        return list(csv.DictReader(flux))


def analyser(dossier: Path, manifeste: list[dict[str, str]]) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    lignes, anomalies = [], []
    analyses: dict[str, dict[str, Any]] = {}
    copies: dict[str, list[str]] = defaultdict(list)
    for entree in manifeste:
        if entree["sha256"]:
            copies[entree["sha256"]].append(entree["chemin_relatif"])

    def signaler(entree: dict[str, str], code: str, detail: str = "") -> None:
        anomalies.append({"document_id": entree["document_id"], "chemin_relatif": entree["chemin_relatif"], "code": code, "detail": detail})

    for entree in manifeste:
        chemin = dossier / entree["chemin_relatif"]
        format_ = FORMATS.get(chemin.suffix.lower(), "autre")
        ligne: dict[str, Any] = dict.fromkeys(COLONNES_TYPOLOGIE, "")
        ligne.update(document_id=entree["document_id"], chemin_relatif=entree["chemin_relatif"], format=format_)
        for code in filter(None, entree["anomalie"].split(";")):
            if code != "doublon":
                signaler(entree, code)
        if entree["etat_lecture"] != "ok" or format_ == "autre":
            illisible = entree["etat_lecture"] in {"illisible", "protege"}
            ligne.update(type_document="non_analysable", lisibilite="illisible" if illisible else "a_traiter")
            ligne["motifs_lisibilite"] = entree["etat_lecture"]
        else:
            try:
                analyse = analyser_pdf(chemin) if format_ == "pdf" else analyser_image(chemin)
            except Exception as erreur:  # un fichier qui ne s'analyse pas est consigné, pas bloquant
                ligne.update(type_document="non_analysable", lisibilite="illisible", motifs_lisibilite=type(erreur).__name__)
                signaler(entree, "analyse_impossible", type(erreur).__name__)
            else:
                motifs = motifs_lisibilite(analyse)
                ligne.update({k: v for k, v in analyse.items() if k in COLONNES_TYPOLOGIE})
                ligne.update(lisibilite="a_verifier" if motifs else "lisible", motifs_lisibilite=";".join(motifs))
                for motif in motifs:
                    signaler(entree, motif)
                if analyse["type_document"] == "mixte":
                    signaler(entree, "type_mixte", f"part de pages scannées {analyse['part_pages_scan']}")
                if analyse["nb_pages"] == 1 and format_ == "pdf":
                    signaler(entree, "page_unique", "couverture ou page isolée : à rattacher à son mémoire")
                if analyse["nb_pages"] > 3 and nom_de_couverture(entree["nom_fichier"]):
                    signaler(entree, "nom_incoherent", f"nom de couverture pour {analyse['nb_pages']} pages")
                if entree["sha256"] and entree["document_id"] not in analyses:
                    analyses[entree["document_id"]] = analyse
        if len(copies.get(entree["sha256"], [])) > 1:
            ligne["groupe_doublon"] = entree["document_id"]
            autres = [c for c in copies[entree["sha256"]] if c != entree["chemin_relatif"]]
            signaler(entree, "doublon_exact", f"{len(autres)} autre(s) copie(s)")
        lignes.append(ligne)

    liens = quasi_doublons(analyses)
    for ligne in lignes:
        voisins = sorted(liens.get(ligne["document_id"], set()))
        if voisins:
            ligne["quasi_doublon_de"] = ";".join(voisins)
            anomalies.append(
                {
                    "document_id": ligne["document_id"],
                    "chemin_relatif": ligne["chemin_relatif"],
                    "code": "quasi_doublon",
                    "detail": ";".join(voisins),
                }
            )
    return lignes, anomalies


def bilan(lignes: list[dict[str, Any]], anomalies: list[dict[str, str]]) -> dict[str, Any]:
    """Effectifs seulement, sans nom de fichier : publiable."""
    uniques = {rec["document_id"]: rec for rec in lignes}
    return {
        "fichiers": len(lignes),
        "documents_distincts": len(uniques),
        "type_document": dict(sorted(Counter(rec["type_document"] for rec in uniques.values()).items())),
        "format": dict(sorted(Counter(rec["format"] for rec in uniques.values()).items())),
        "lisibilite": dict(sorted(Counter(rec["lisibilite"] for rec in uniques.values()).items())),
        "anomalies": dict(sorted(Counter(a["code"] for a in anomalies).items())),
        "regles": {
            "pages_max": PAGES_MAX,
            "couverture_scan": COUVERTURE_SCAN,
            "caracteres_texte": CARACTERES_TEXTE,
            "dpi_min": DPI_MIN,
            "nettete_min": NETTETE_MIN,
            "contraste_min": CONTRASTE_MIN,
        },
    }


def ecrire_csv(chemin: Path, colonnes: list[str], lignes: list[dict[str, Any]]) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=colonnes, extrasaction="ignore")
        ecrivain.writeheader()
        ecrivain.writerows(lignes)


def main() -> None:
    parser = argparse.ArgumentParser(description="Typologie, doublons et lisibilité des documents inventoriés")
    parser.add_argument("--entree", type=Path, required=True, help="dossier inventorié")
    parser.add_argument("--manifeste", type=Path, required=True, help="manifest.csv produit par l'inventaire")
    parser.add_argument("--sortie", type=Path, required=True, help="dossier privé des tableaux")
    parser.add_argument("--bilan", type=Path, help="fichier JSON des effectifs (publiable)")
    args = parser.parse_args()

    lignes, anomalies = analyser(args.entree, lire_manifeste(args.manifeste))
    ecrire_csv(args.sortie / "typologie.csv", COLONNES_TYPOLOGIE, lignes)
    ecrire_csv(args.sortie / "anomalies.csv", COLONNES_ANOMALIES, anomalies)
    resume = bilan(lignes, anomalies)
    if args.bilan:
        args.bilan.parent.mkdir(parents=True, exist_ok=True)
        args.bilan.write_text(json.dumps(resume, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Types :", resume["type_document"])
    print("Lisibilité :", resume["lisibilite"])
    print("Anomalies :", resume["anomalies"])


if __name__ == "__main__":
    main()
