"""Géométrie des boîtes annotées et galerie des erreurs de détection (tâches J3 restées sans livrable).

``geometrie`` (tâche prévue pour KWARISSA LADA Lydia) : boîtes vides ou hors de la page, trop petites, qui se
recouvrent, et cadrage par classe (taille et position médianes). ``galerie`` (tâche prévue pour MATOUKAM CHOMSEM
Mary) : une planche par type d'erreur, zone vraie en vert et boîte proposée en rouge, avec un index CSV.

La galerie montre des pages : elle s'écrit hors du dépôt et le programme refuse un dossier du dépôt. Seul le
bilan chiffré de la géométrie est versionné.

Usage, depuis ``ai-service/axe1`` :
    python -m sous_axe_1_3_detection.geometrie_et_erreurs geometrie
    python -m sous_axe_1_3_detection.geometrie_et_erreurs galerie --detecteur heuristique --sortie <dossier privé>
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from commun.config import RACINE_AXE1, charger_configuration
from commun.contrats import CLASSES_ZONES
from commun.fichiers_json import ecrire_json
from sous_axe_1_3_detection.detecteurs import HeuristiqueMiseEnPage, meilleure_par_classe
from sous_axe_1_3_detection.diagnostic_zones import categorie
from sous_axe_1_3_detection.donnees_detection import Couverture, charger_couvertures
from sous_axe_1_3_detection.format_yolo.regles_boites import HAUTEUR_MIN, LARGEUR_MIN
from sous_axe_1_3_detection.regles_couverture_reelle import HeuristiqueLibelles, meme_endroit

SORTIE = RACINE_AXE1 / "resultats" / "1_3_detection" / "geometrie_boites.json"
RACINE_DEPOT = RACINE_AXE1.parent.parent
DETECTEURS = {"heuristique": HeuristiqueMiseEnPage, "heuristique_libelles": HeuristiqueLibelles}
COLONNES = ["doc_id", "classe", "erreur", "image"]
Boites = list[dict[str, Any]]


def geometrie(couvertures: list[Couverture]) -> dict[str, Any]:
    anomalies: Counter[str] = Counter()
    mesures: dict[str, list[tuple[float, float, float, float]]] = {c: [] for c in CLASSES_ZONES}
    for c in couvertures:
        for i, b in enumerate(c.boites):
            largeur, hauteur = b["x1"] - b["x0"], b["y1"] - b["y0"]
            if largeur <= 0 or hauteur <= 0:
                anomalies["boite_vide"] += 1
                continue
            if b["x0"] < 0 or b["y0"] < 0 or b["x1"] > c.largeur or b["y1"] > c.hauteur:
                anomalies["hors_de_la_page"] += 1
            if largeur / c.largeur < LARGEUR_MIN or hauteur / c.hauteur < HAUTEUR_MIN:
                anomalies["trop_petite"] += 1
            anomalies["recouvrement"] += sum(meme_endroit(b, autre, 0.02) for autre in c.boites[i + 1 :] if autre["x1"] > autre["x0"])
            centre = ((b["x0"] + b["x1"]) / 2 / c.largeur, (b["y0"] + b["y1"]) / 2 / c.hauteur)
            mesures[b["classe"]].append((largeur / c.largeur, hauteur / c.hauteur, *centre))
        anomalies["classe_en_double"] += len(c.boites) - len({b["classe"] for b in c.boites})
    noms = ("largeur", "hauteur", "centre_x", "centre_y")
    return {
        "couvertures": len(couvertures),
        "boites": sum(len(c.boites) for c in couvertures),
        "anomalies": {k: int(v) for k, v in sorted(anomalies.items()) if v},
        "cadrage_median_relatif": {
            classe: {nom: round(float(v), 4) for nom, v in zip(noms, np.median(np.array(m), axis=0), strict=True)}
            for classe, m in mesures.items()
            if m
        },
    }


def erreurs_de_page(verite: Boites, predictions: Boites) -> list[tuple[str, str]]:
    """Couples (classe, erreur) : zone vraie non trouvée (faux négatif) ou boîte sans zone correspondante (faux positif)."""
    manques = [(z["classe"], categorie(z, predictions)) for z in verite]
    trouvees = {classe for classe, nom in manques if nom == "trouvee"}
    return [m for m in manques if m[1] != "trouvee"] + [(p["classe"], "faux_positif") for p in predictions if p["classe"] not in trouvees]


def dessiner(page: Image.Image, verite: Boites, predictions: Boites, classe: str) -> Image.Image:
    image = page.convert("RGB")
    dessin = ImageDraw.Draw(image)
    for boites, couleur in ((verite, (0, 140, 60)), (predictions, (200, 30, 30))):
        for b in (b for b in boites if b["classe"] == classe):
            dessin.rectangle([b["x0"], b["y0"], b["x1"], b["y1"]], outline=couleur, width=4)
    image.thumbnail((620, 880))
    return image


def galerie(couvertures: list[Couverture], detecteur: Any, seuil: float, sortie: Path) -> dict[str, int]:
    if sortie.resolve().is_relative_to(RACINE_DEPOT):
        raise PermissionError("la galerie montre des pages : choisir un dossier hors du dépôt")
    sortie.mkdir(parents=True, exist_ok=True)
    lignes = []
    for c in couvertures:
        predictions = meilleure_par_classe(detecteur.predire(c), seuil)
        for classe, erreur in erreurs_de_page(c.boites, predictions):
            nom = f"{classe}_{erreur}_{c.doc_id}.png"
            with Image.open(c.image) as page:
                dessiner(page, c.boites, predictions, classe).save(sortie / nom)
            lignes.append({"doc_id": c.doc_id, "classe": classe, "erreur": erreur, "image": nom})
    with (sortie / "index.csv").open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=COLONNES)
        ecrivain.writeheader()
        ecrivain.writerows(lignes)
    return dict(Counter(f"{x['classe']} {x['erreur']}" for x in lignes))


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sous = analyseur.add_subparsers(dest="commande", required=True)
    sous.add_parser("geometrie")
    g = sous.add_parser("galerie")
    g.add_argument("--detecteur", choices=sorted(DETECTEURS), default="heuristique")
    g.add_argument("--sortie", type=Path, required=True)
    a = analyseur.parse_args(argv)
    config = charger_configuration()
    couvertures = charger_couvertures(config)
    if a.commande == "geometrie":
        bilan = geometrie(couvertures)
        ecrire_json(SORTIE, bilan)
        print({k: bilan[k] for k in ("couvertures", "boites", "anomalies")})
        return 0
    validation = [c for c in couvertures if c.pli == 0]
    detecteur = DETECTEURS[a.detecteur](config.section("corpus")["dpi_rendu"])
    print(
        len(validation),
        "couvertures de validation :",
        galerie(validation, detecteur, config.section("detection")["seuil_confiance"], a.sortie),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
