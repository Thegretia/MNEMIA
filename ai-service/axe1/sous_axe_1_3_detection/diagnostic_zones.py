"""Diagnostic d'un détecteur sur un jeu annoté au format YOLO (méthode de TCHATCHOUANG Aelle, étape 24).

La mAP dit combien, ce diagnostic dit pourquoi. Chaque vraie zone tombe dans une catégorie :

- ``trouvee`` : une boîte de la même classe la recouvre avec un IoU d'au moins 0,5 ;
- ``autre_classe`` : la zone est bien recouverte, mais sous un autre nom ;
- ``mal_placee`` : la meilleure boîte de la même classe a un IoU entre 0,1 et 0,5 ;
- ``aucune_boite`` : rien d'utile au même endroit.

La commande mesure aussi l'AP@0,5 de chaque classe et la mAP@0,5 avec la fonction de l'axe
(``experiences_detection.map_50``). Elle sert à comparer plusieurs poids sur les mêmes vraies pages.
Les pages et les étiquettes restent privées : seuls des agrégats sont écrits.

Usage, depuis ``ai-service/axe1`` :
    python -m sous_axe_1_3_detection.diagnostic_zones --images IMAGES --labels LABELS --poids best.pt \\
        --taille-image 960 --sortie bilan.json
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from commun.contrats import CLASSES_ZONES
from commun.fichiers_json import ecrire_json
from commun.hachage import sha256_fichier
from commun.metriques import iou
from sous_axe_1_3_detection.detecteurs import DetecteurYOLO
from sous_axe_1_3_detection.donnees_detection import Couverture
from sous_axe_1_3_detection.experiences_detection import map_50
from sous_axe_1_3_detection.format_yolo.regles_boites import depuis_yolo, verifier_fichier

CATEGORIES = ("trouvee", "autre_classe", "mal_placee", "aucune_boite")
IOU_TROUVEE = 0.5
IOU_PROCHE = 0.1
SEUIL_DIAGNOSTIC = 0.05
EXTENSIONS = {".png", ".jpg", ".jpeg"}
Boites = list[dict[str, Any]]


def _coins(boite: dict[str, Any]) -> np.ndarray:
    return np.array([boite["x0"], boite["y0"], boite["x1"], boite["y1"]], dtype=float)


def categorie(zone: dict[str, Any], predictions: Boites) -> str:
    """Catégorie d'une vraie zone d'après toutes les boîtes proposées sur la page."""
    meme = max((iou(_coins(zone), _coins(p)) for p in predictions if p["classe"] == zone["classe"]), default=0.0)
    autre = max((iou(_coins(zone), _coins(p)) for p in predictions if p["classe"] != zone["classe"]), default=0.0)
    if meme >= IOU_TROUVEE:
        return "trouvee"
    if autre >= IOU_TROUVEE:
        return "autre_classe"
    return "mal_placee" if meme >= IOU_PROCHE else "aucune_boite"


def diagnostic(verite: dict[str, Boites], predictions: dict[str, Boites], seuil: float = SEUIL_DIAGNOSTIC) -> dict[str, Any]:
    """Effectif de chaque catégorie, au total et par classe."""
    compteurs = {cle: Counter[str]() for cle in ("total", *CLASSES_ZONES)}
    for page, zones in verite.items():
        retenues = [p for p in predictions.get(page, []) if p.get("confiance", 1.0) >= seuil]
        for zone in zones:
            nom = categorie(zone, retenues)
            compteurs["total"][nom] += 1
            compteurs[zone["classe"]][nom] += 1
    return {cle: {c: compteur[c] for c in CATEGORIES} for cle, compteur in compteurs.items()}


def lire_verite(etiquette: Path, largeur: int, hauteur: int) -> Boites:
    lignes = etiquette.read_text(encoding="utf-8").splitlines()
    zones = []
    for ligne in (x for x in lignes if x.strip()):
        classe, xc, yc, w, h = ligne.split()
        x0, y0, x1, y1 = depuis_yolo(float(xc), float(yc), float(w), float(h), largeur, hauteur)
        zones.append({"classe": CLASSES_ZONES[int(classe)], "x0": x0, "y0": y0, "x1": x1, "y1": y1})
    return zones


def charger_jeu(images: Path, labels: Path) -> list[Couverture]:
    """Couvertures et zones annotées ; refuse une étiquette absente ou invalide (plusieurs boîtes d'une classe permises)."""
    couvertures = []
    for image in sorted(p for p in images.iterdir() if p.suffix.lower() in EXTENSIONS):
        etiquette = labels / f"{image.stem}.txt"
        erreurs = verifier_fichier(etiquette.read_text(encoding="utf-8").splitlines()) if etiquette.is_file() else ["étiquette absente"]
        if graves := [e for e in erreurs if "deux boîtes" not in e]:
            raise ValueError(f"{image.stem} : {graves[0]}")
        with Image.open(image) as ouverte:
            largeur, hauteur = ouverte.size
        zones = lire_verite(etiquette, largeur, hauteur)
        couvertures.append(Couverture(image.stem, image, largeur, hauteur, "scan", image, -1, zones))
    if not couvertures:
        raise ValueError("aucune image")
    return couvertures


def bilan(couvertures: list[Couverture], predictions: dict[str, Boites]) -> dict[str, Any]:
    map50, ap = map_50(couvertures, predictions, IOU_TROUVEE)
    verite = {c.doc_id: c.boites for c in couvertures}
    par_page = [sum(b["confiance"] >= 0.25 for b in predictions.get(c.doc_id, [])) for c in couvertures]
    return {
        "pages": len(couvertures),
        "zones": sum(len(v) for v in verite.values()),
        "map50": round(map50, 4),
        "ap50_par_classe": {classe: None if np.isnan(v) else round(v, 4) for classe, v in ap.items()},
        "diagnostic": diagnostic(verite, predictions),
        "boites_par_page_confiance_025": round(float(np.mean(par_page)), 2),
    }


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for option in ("--images", "--labels", "--poids", "--sortie"):
        analyseur.add_argument(option, type=Path, required=True)
    analyseur.add_argument("--taille-image", type=int, required=True)
    a = analyseur.parse_args(argv)
    couvertures = charger_jeu(a.images, a.labels)
    detecteur = DetecteurYOLO(a.poids, a.taille_image)
    predictions = {c.doc_id: detecteur.predire(c) for c in couvertures}
    resultat = {"poids_sha256": sha256_fichier(a.poids), "taille_image": a.taille_image, **bilan(couvertures, predictions)}
    ecrire_json(a.sortie, resultat)
    print({k: resultat[k] for k in ("pages", "zones", "map50", "ap50_par_classe")}, resultat["diagnostic"]["total"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
