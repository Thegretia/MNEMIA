"""Détection des doublons avant tout découpage.

Deux signaux : l'empreinte SHA-256 du fichier (copie exacte) et une
signature de contenu. Trois signatures ont été comparées sur les doublons
injectés (voir analyse_doublons.py et le journal de décisions) :

- ``dhash`` : hachage par différence de chaque page, distance de Hamming moyenne ;
- ``densite_encre`` : densité d'encre binarisée sur une grille grossière, 1 - corrélation ;
- ``texte_couverture`` : texte de la couverture (couche texte ou OCR Tesseract),
  distance 1 - similarité normalisée de Levenshtein (Indel).

Les documents liés forment un groupe qui ne sera jamais séparé.
"""

from __future__ import annotations

import argparse
import re
import unicodedata
from collections import defaultdict
from collections.abc import Callable
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pdfplumber
from PIL import Image
from rapidfuzz import fuzz

from commun.config import Configuration, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal

journal = configurer_journal("doublons")
Signature = Any


def _dhash_page(chemin: Path, cote: int = 16) -> np.ndarray:
    image = Image.open(chemin).convert("L").resize((cote + 1, cote), Image.Resampling.LANCZOS)
    pixels = np.asarray(image, dtype=np.int16)
    return (pixels[:, 1:] > pixels[:, :-1]).flatten()


def _densite_page(chemin: Path) -> np.ndarray:
    gris = np.asarray(Image.open(chemin).convert("L"))
    gris = cv2.medianBlur(cv2.resize(gris, (240, 340), interpolation=cv2.INTER_AREA), 3)
    _, binaire = cv2.threshold(gris, 0, 1, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    cellules = binaire.reshape(34, 10, 24, 10).mean(axis=(1, 3)).flatten()
    cellules = cellules - cellules.mean()
    norme = float(np.linalg.norm(cellules))
    return cellules / norme if norme > 0 else cellules


def normaliser_signature_texte(texte: str) -> str:
    sans_accents = unicodedata.normalize("NFKD", texte.lower())
    sans_accents = "".join(c for c in sans_accents if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sans_accents).split())


def texte_couverture(document: dict[str, Any], racine: Path) -> str:
    """Couche texte de la page 1 si elle existe, sinon OCR Tesseract de l'image de page.

    Le fond est normalisé avant OCR : sans cela, 4 scans ombrés sur 572 donnaient
    un texte vide (mesure du 16 décembre 2026, voir le journal de décisions).
    """
    if document["type_pdf"] == "numerique":
        with pdfplumber.open(racine / document["fichier"]) as pdf:
            return pdf.pages[0].extract_text() or ""
    from commun.pretraitement_image import normaliser_fond
    from sous_axe_1_4_extraction.ocr import MoteurTesseract

    image = np.asarray(Image.open(racine / document["pages"][0]["image"]).convert("L"))
    return MoteurTesseract("fra", psm=3).reconnaitre(normaliser_fond(image)).texte


def _signature(arguments: tuple[str, dict[str, Any], Path]) -> tuple[str, Signature]:
    methode, document, racine = arguments
    if methode == "dhash":
        return document["doc_id"], [_dhash_page(racine / p["image"]) for p in document["pages"]]
    if methode == "densite_encre":
        return document["doc_id"], np.stack([_densite_page(racine / p["image"]) for p in document["pages"]])
    return document["doc_id"], normaliser_signature_texte(texte_couverture(document, racine))


def _distance_dhash(a: Signature, b: Signature) -> float:
    if len(a) != len(b):
        return float("inf")
    return float(np.mean([np.mean(x != y) for x, y in zip(a, b, strict=True)]))


def _distance_densite(a: Signature, b: Signature) -> float:
    if len(a) != len(b):
        return float("inf")
    return float(np.mean(1.0 - np.sum(a * b, axis=1)))


def _distance_texte(a: Signature, b: Signature) -> float:
    return 1.0 - fuzz.ratio(a, b) / 100.0


DISTANCES: dict[str, Callable[[Signature, Signature], float]] = {
    "dhash": _distance_dhash,
    "densite_encre": _distance_densite,
    "texte_couverture": _distance_texte,
}
METHODE_RETENUE = "texte_couverture"


def calculer_signatures(methode: str, documents: list[dict[str, Any]], racine: Path, processus: int = 4) -> dict[str, Signature]:
    with Pool(processus) as pool:
        return dict(pool.map(_signature, [(methode, d, racine) for d in documents], chunksize=8))


def toutes_distances(methode: str, signatures: dict[str, Signature]) -> dict[tuple[str, str], float]:
    distance = DISTANCES[methode]
    ids = sorted(signatures)
    return {(a, b): distance(signatures[a], signatures[b]) for i, a in enumerate(ids) for b in ids[i + 1 :]}


class _Union:
    def __init__(self, elements: list[str]) -> None:
        self.parent = {e: e for e in elements}

    def trouver(self, e: str) -> str:
        while self.parent[e] != e:
            self.parent[e] = self.parent[self.parent[e]]
            e = self.parent[e]
        return e

    def unir(self, a: str, b: str) -> None:
        ra, rb = self.trouver(a), self.trouver(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def regrouper(
    documents: list[dict[str, Any]], distances: dict[tuple[str, str], float], seuil: float
) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Groupe de chaque document (union des paires liées) et liste des paires détectées."""
    ids = [d["doc_id"] for d in documents]
    union = _Union(ids)
    paires: list[dict[str, Any]] = []
    par_hash: dict[str, list[str]] = defaultdict(list)
    for d in documents:
        par_hash[d["sha256"]].append(d["doc_id"])
    for membres in par_hash.values():
        for autre in membres[1:]:
            union.unir(membres[0], autre)
            paires.append({"a": membres[0], "b": autre, "motif": "sha256_identique", "distance": 0.0})
    for (a, b), dist in sorted(distances.items()):
        if dist <= seuil and union.trouver(a) != union.trouver(b):
            union.unir(a, b)
            paires.append({"a": a, "b": b, "motif": METHODE_RETENUE, "distance": round(dist, 4)})
    groupes = {e: "G-" + union.trouver(e)[4:] for e in ids}
    return groupes, paires


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--seuil", type=float, required=True, help="distance maximale entre doublons")
    arguments = analyseur.parse_args()
    config: Configuration = charger_configuration()
    documents = lire_json(config.chemin("manifeste"), schema="documents")["documents"]
    cache = config.chemin("caches") / f"signatures_{METHODE_RETENUE}.json"
    if cache.exists():
        signatures = lire_json(cache)
    else:
        signatures = calculer_signatures(METHODE_RETENUE, documents, config.racine_donnees)
        ecrire_json(cache, signatures)
    groupes, paires = regrouper(documents, toutes_distances(METHODE_RETENUE, signatures), arguments.seuil)
    ecrire_json(
        config.chemin("doublons"),
        {"methode": METHODE_RETENUE, "seuil": arguments.seuil, "paires": paires, "groupes": groupes},
    )
    journal.info("%d paires de doublons, %d groupes", len(paires), len(set(groupes.values())))


if __name__ == "__main__":
    main()
