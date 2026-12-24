"""Jeu de détection : couvertures de la classe mémoire du développement et export au format YOLO.

Le format YOLO attend une ligne « classe cx cy l h » par boîte, coordonnées
normalisées dans [0, 1]. Seuls les plis du développement sont exportés.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from commun.config import Configuration, charger_configuration
from commun.contrats import CLASSES_ZONES
from commun.fichiers_json import lire_json
from commun.journalisation import configurer_journal

journal = configurer_journal("donnees_detection")


@dataclass
class Couverture:
    doc_id: str
    image: Path
    largeur: int
    hauteur: int
    type_pdf: str
    fichier_pdf: Path
    pli: int
    boites: list[dict[str, Any]]


def charger_couvertures(config: Configuration | None = None) -> list[Couverture]:
    config = config or charger_configuration()
    decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")
    documents = {d["doc_id"]: d for d in lire_json(config.chemin("manifeste"), schema="documents")["documents"]}
    annotations = lire_json(config.chemin("annotations"), schema="annotations")["annotations"]
    couvertures = []
    for a in annotations:
        if a["label"] != "memoire":
            continue
        if a["doc_id"] not in decoupage["plis"]:
            raise RuntimeError(f"{a['doc_id']} hors développement")
        d = documents[a["doc_id"]]
        couvertures.append(
            Couverture(
                doc_id=a["doc_id"],
                image=config.racine_donnees / d["pages"][0]["image"],
                largeur=a["largeur"],
                hauteur=a["hauteur"],
                type_pdf=d["type_pdf"],
                fichier_pdf=config.racine_donnees / d["fichier"],
                pli=decoupage["plis"][a["doc_id"]],
                boites=a["boites"],
            )
        )
    return couvertures


def ligne_yolo(boite: dict[str, Any], largeur: int, hauteur: int) -> str:
    cx = (boite["x0"] + boite["x1"]) / 2 / largeur
    cy = (boite["y0"] + boite["y1"]) / 2 / hauteur
    lb = (boite["x1"] - boite["x0"]) / largeur
    hb = (boite["y1"] - boite["y0"]) / hauteur
    return f"{CLASSES_ZONES.index(boite['classe'])} {cx:.6f} {cy:.6f} {lb:.6f} {hb:.6f}"


def exporter_yolo(couvertures: list[Couverture], pli_validation: int, dossier: Path) -> Path:
    """Crée images/, labels/ et data.yaml ; les images sont des liens symboliques vers le corpus."""
    for partie in ("train", "val"):
        for sous in ("images", "labels"):
            (dossier / sous / partie).mkdir(parents=True, exist_ok=True)
    for c in couvertures:
        partie = "val" if c.pli == pli_validation else "train"
        lien = dossier / "images" / partie / f"{c.doc_id}.png"
        if not lien.exists():
            lien.symlink_to(c.image)
        lignes = [ligne_yolo(b, c.largeur, c.hauteur) for b in c.boites]
        (dossier / "labels" / partie / f"{c.doc_id}.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    yaml = dossier / "data.yaml"
    noms = "\n".join(f"  {i}: {n}" for i, n in enumerate(CLASSES_ZONES))
    yaml.write_text(f"path: {dossier}\ntrain: images/train\nval: images/val\nnames:\n{noms}\n", encoding="utf-8")
    journal.info("jeu YOLO écrit dans %s", dossier)
    return yaml
