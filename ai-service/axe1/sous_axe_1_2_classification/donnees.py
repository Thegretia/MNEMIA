"""Jeu d'entrée du classifieur : doc_id, label, liens image et texte, pli, année.

Le texte d'un document est celui de ses deux premières pages : couche texte
pour les PDF numériques, OCR Tesseract (prétraitement retenu en 1.4) pour les
scans. Le chargement refuse tout identifiant absent du développement, ce qui
rend impossible l'usage accidentel du test scellé.
"""

from __future__ import annotations

from dataclasses import dataclass
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
import pdfplumber
from PIL import Image

from commun.config import RACINE_AXE1, Configuration, charger_configuration
from commun.contrats import cible_label
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from commun.pretraitement_image import VARIANTES

PAGES_TEXTE = 2
HAUTEUR_IMAGE = 192
LARGEUR_IMAGE = 136
journal = configurer_journal("donnees_classification")


@dataclass
class JeuClassification:
    doc_ids: list[str]
    y: np.ndarray
    images: np.ndarray
    textes: list[str]
    plis: np.ndarray
    annees: np.ndarray
    types_pdf: list[str]
    groupes: list[str]


def variante_retenue() -> str:
    synthese = RACINE_AXE1 / "resultats" / "1_4_extraction" / "pretraitement_decision.json"
    return str(lire_json(synthese)["retenue"])


def texte_document(document: dict[str, Any], racine: Path, variante: str) -> str:
    """Texte des premières pages ; vide si aucune lecture n'est possible."""
    if document["type_pdf"] == "numerique":
        with pdfplumber.open(racine / document["fichier"]) as pdf:
            return "\n".join((page.extract_text() or "") for page in pdf.pages[:PAGES_TEXTE])
    from sous_axe_1_4_extraction.ocr import MoteurTesseract

    moteur = MoteurTesseract("fra", psm=3)
    morceaux = []
    for page in document["pages"][:PAGES_TEXTE]:
        gris = np.asarray(Image.open(racine / page["image"]).convert("L"))
        morceaux.append(moteur.reconnaitre(VARIANTES[variante](gris)).texte)
    return "\n".join(morceaux)


def _tache_texte(arguments: tuple[dict[str, Any], Path, str]) -> tuple[str, str]:
    document, racine, variante = arguments
    return document["doc_id"], texte_document(document, racine, variante)


def image_couverture(chemin: Path) -> np.ndarray:
    image = Image.open(chemin).convert("L").resize((LARGEUR_IMAGE, HAUTEUR_IMAGE), Image.Resampling.LANCZOS)
    return np.asarray(image, dtype=np.uint8)


def construire_caches(config: Configuration) -> None:
    """Calcule une fois les textes et les vignettes de couverture du développement."""
    documents = documents_developpement(config)
    variante = variante_retenue()
    cache_textes = config.chemin("caches") / "textes_classification.json"
    if not cache_textes.exists():
        with Pool(4) as pool:
            textes = dict(pool.map(_tache_texte, [(d, config.racine_donnees, variante) for d in documents], chunksize=4))
        ecrire_json(cache_textes, {"variante_ocr": variante, "textes": textes})
    cache_images = config.chemin("caches") / "couvertures.npz"
    if not cache_images.exists():
        images = np.stack([image_couverture(config.racine_donnees / d["pages"][0]["image"]) for d in documents])
        np.savez_compressed(cache_images, doc_ids=np.array([d["doc_id"] for d in documents]), images=images)


def documents_developpement(config: Configuration) -> list[dict[str, Any]]:
    decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")
    autorises = set(decoupage["developpement"])
    documents = lire_json(config.chemin("manifeste"), schema="documents")["documents"]
    intrus = [d["doc_id"] for d in documents if d["doc_id"] not in autorises]
    if intrus:
        raise RuntimeError(f"documents hors développement dans le manifeste de travail : {intrus[:5]}")
    return documents


def charger_jeu(config: Configuration | None = None) -> JeuClassification:
    config = config or charger_configuration()
    construire_caches(config)
    documents = documents_developpement(config)
    decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")
    textes = lire_json(config.chemin("caches") / "textes_classification.json")["textes"]
    archive = np.load(config.chemin("caches") / "couvertures.npz")
    position = {str(i): k for k, i in enumerate(archive["doc_ids"])}
    ids = [d["doc_id"] for d in documents]
    journal.info("%d documents de développement chargés", len(ids))
    return JeuClassification(
        doc_ids=ids,
        y=np.array([cible_label(d["label"]) for d in documents]),
        images=archive["images"][[position[i] for i in ids]],
        textes=[textes[i] for i in ids],
        plis=np.array([decoupage["plis"][i] for i in ids]),
        annees=np.array([d["annee"] for d in documents]),
        types_pdf=[d["type_pdf"] for d in documents],
        groupes=[d["groupe"] if "groupe" in d else d["doc_id"] for d in documents],
    )
