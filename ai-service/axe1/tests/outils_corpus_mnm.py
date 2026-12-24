"""Mini corpus synthétique au format de la chaîne (MNM-XXXXXX), pour les tests.

Écrit sous une racine temporaire : manifeste et annotations conformes au contrat,
``decoupage.json`` (pli 0 = validation), pages PNG et PDF d'une page.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw

LARGEUR, HAUTEUR = 310, 438  # A4 réduite, même ratio que la chaîne


def _sha(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def creer_corpus(racine: Path, n: int = 10, pli_validation: int = 0) -> dict:
    """Crée ``n`` documents (moitié mémoires, moitié autres) ; plis tournants 0 à 4."""
    pdfs, pages, manifest, splits = (
        racine / "corpus" / "pdf",
        racine / "corpus" / "pages",
        racine / "corpus" / "manifest",
        racine / "corpus" / "splits",
    )
    for dossier in (pdfs, pages, manifest, splits):
        dossier.mkdir(parents=True, exist_ok=True)
    documents, annotations, plis = [], [], {}
    for i in range(1, n + 1):
        doc_id = f"MNM-{i:06d}"
        label = "memoire" if i % 2 else "autre"
        image = Image.new("RGB", (LARGEUR, HAUTEUR), "white")
        dessin = ImageDraw.Draw(image)
        boites = []
        if label == "memoire":
            zones = {
                "THEME": (30, 90, 280, 120),
                "AUTEURS": (30, 160, 150, 180),
                "ENCADRANTS": (30, 220, 150, 236),
                "ANNEE": (120, 330, 190, 344),
            }
            for classe, (x0, y0, x1, y1) in zones.items():
                dessin.rectangle((x0, y0, x1, y1), fill="black")
                boites.append({"classe": classe, "x0": x0, "y0": y0, "x1": x1, "y1": y1})
        else:
            dessin.rectangle((20 + i, 40, 290, 60 + 5 * i), fill="gray")
        dessin.rectangle((10 + (7 * i) % 280, 420, 14 + (7 * i) % 280, 424), fill="black")  # page unique par document
        png = pages / f"{doc_id}_p1.png"
        image.save(png)
        pdf = pdfs / f"{doc_id}.pdf"
        doc = pymupdf.open()
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 120), f"DOCUMENT SYNTHETIQUE {doc_id}")
        doc.set_metadata({"title": doc_id, "keywords": "synthetique=1"})
        doc.save(pdf)
        doc.close()
        documents.append(
            {
                "doc_id": doc_id,
                "fichier": f"corpus/pdf/{doc_id}.pdf",
                "sha256": _sha(pdf),
                "type_pdf": "numerique" if i % 3 else "scan",
                "label": label,
                "sous_type": "memoire_master" if label == "memoire" else "rapport",
                "annee": 2010 + i,
                "nb_pages": 1,
                "groupe": f"G-{i:06d}",
                "pages": [
                    {"page": 1, "image": f"corpus/pages/{doc_id}_p1.png", "largeur": LARGEUR, "hauteur": HAUTEUR, "sha256": _sha(png)}
                ],
                "provenance": "synthétique : test",
            }
        )
        annotations.append(
            {
                "doc_id": doc_id,
                "label": label,
                "page": 1,
                "largeur": LARGEUR,
                "hauteur": HAUTEUR,
                "boites": boites,
                "champs": {
                    "theme": f"Thème {i}" if label == "memoire" else "",
                    "auteurs": ["NOM Prénom"],
                    "encadrants": ["ENCADRANT Un"],
                    "annee": str(2010 + i),
                    "resume": "",
                },
            }
        )
        plis[doc_id] = (i - 1) % 5
    (manifest / "documents.json").write_text(
        json.dumps({"version_contrat": "1.0", "corpus": "test", "synthetique": True, "documents": documents}), encoding="utf-8"
    )
    (manifest / "annotations.json").write_text(
        json.dumps(
            {
                "version_contrat": "1.0",
                "classes": ["THEME", "AUTEURS", "ENCADRANTS", "ANNEE"],
                "repere": "pixels de la page 1",
                "annotations": annotations,
            }
        ),
        encoding="utf-8",
    )
    ids = sorted(plis)
    decoupage = {
        "graine": 1,
        "regle": "test",
        "developpement": ids,
        "plis": plis,
        "validation_pli": pli_validation,
        "entrainement": [i for i in ids if plis[i] != pli_validation],
        "validation": [i for i in ids if plis[i] == pli_validation],
        "temporel": {},
    }
    (splits / "decoupage.json").write_text(json.dumps(decoupage), encoding="utf-8")
    return decoupage
