"""Audit des images d'entrée du classifieur : cas flous, mal cadrés ou atypiques (tâche J2 de KWARISSA).

Pour la couverture (page 1) de chaque document du développement, mesure :
netteté (variance du laplacien), contraste (écart-type), luminosité, part
d'encre, boîte englobante de l'encre (marges), inclinaison, format.

Deux sortes d'anomalies :

- règles absolues, valables pour toute page de garde : page quasi vide,
  encre collée à un bord (mal cadrée), inclinaison > 2°, format éloigné
  de l'A4, résolution trop faible pour l'OCR ;
- valeurs atypiques du lot : netteté, contraste, luminosité ou part d'encre
  à plus de 3,5 écarts absolus médians de la médiane (z robuste), calculés
  séparément pour les PDF numériques et les scans, qui n'ont pas les mêmes
  distributions.

Usage, depuis ``ai-service/axe1`` (MNEMIA_AXE1_DONNEES positionnée) :
    python -m sous_axe_1_1_corpus.controles.audit_images [--sortie resultats/1_1_corpus]
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.pretraitement_image import estimer_inclinaison, nettete_laplacien

SEUIL_ENCRE = 128  # niveau de gris sous lequel un pixel compte comme encre
PART_ENCRE_MIN = 0.003
MARGE_BORD = 0.01  # encre à moins de 1 % d'un bord : page mal cadrée
INCLINAISON_MAX = 2.0
RAPPORT_A4 = 297 / 210
ECART_FORMAT_MAX = 0.03
COTE_MIN_PX = 1000
Z_ROBUSTE_MAX = 3.5
MESURES_LOT = ("nettete", "contraste", "luminosite", "part_encre")
# Une netteté ou un contraste élevés ne gênent pas l'OCR ni le classifieur : seul le côté faible est signalé.
SENS_SIGNALES = {"nettete": "faible", "contraste": "faible", "luminosite": "deux", "part_encre": "deux"}
BORNE_INCLINAISON = 3.0  # borne de la recherche d'angle de estimer_inclinaison
COLONNES = [
    "doc_id",
    "type_pdf",
    "label",
    "largeur",
    "hauteur",
    "nettete",
    "contraste",
    "luminosite",
    "part_encre",
    "marge_haut",
    "marge_bas",
    "marge_gauche",
    "marge_droite",
    "inclinaison",
    "anomalies",
]


def mesurer(gris: np.ndarray) -> dict[str, float]:
    hauteur, largeur = gris.shape
    encre = gris < SEUIL_ENCRE
    mesures = {
        "largeur": float(largeur),
        "hauteur": float(hauteur),
        "nettete": round(nettete_laplacien(gris), 1),
        "contraste": round(float(gris.std()), 2),
        "luminosite": round(float(gris.mean()), 2),
        "part_encre": round(float(encre.mean()), 5),
        "inclinaison": round(float(estimer_inclinaison(gris)), 2) if encre.any() else 0.0,
    }
    if encre.any():
        lignes, colonnes = np.flatnonzero(encre.any(axis=1)), np.flatnonzero(encre.any(axis=0))
        mesures |= {
            "marge_haut": round(lignes[0] / hauteur, 4),
            "marge_bas": round(1 - (lignes[-1] + 1) / hauteur, 4),
            "marge_gauche": round(colonnes[0] / largeur, 4),
            "marge_droite": round(1 - (colonnes[-1] + 1) / largeur, 4),
        }
    else:
        mesures |= {"marge_haut": 1.0, "marge_bas": 1.0, "marge_gauche": 1.0, "marge_droite": 1.0}
    return mesures


def anomalies_absolues(m: dict[str, float]) -> list[str]:
    anomalies = []
    if m["part_encre"] < PART_ENCRE_MIN:
        anomalies.append("page quasi vide")
    bords = [cote for cote in ("haut", "bas", "gauche", "droite") if m[f"marge_{cote}"] < MARGE_BORD]
    if bords and m["part_encre"] >= PART_ENCRE_MIN:
        anomalies.append("encre au bord (" + ", ".join(bords) + ")")
    if abs(m["inclinaison"]) >= BORNE_INCLINAISON:
        anomalies.append("inclinaison non mesurable (angle estimé à la borne de recherche)")
    elif abs(m["inclinaison"]) > INCLINAISON_MAX:
        anomalies.append(f"inclinaison {m['inclinaison']}°")
    if abs(m["hauteur"] / m["largeur"] - RAPPORT_A4) / RAPPORT_A4 > ECART_FORMAT_MAX:
        anomalies.append("format différent de l'A4")
    if min(m["largeur"], m["hauteur"]) < COTE_MIN_PX:
        anomalies.append("résolution faible")
    return anomalies


def z_robustes(valeurs: np.ndarray) -> np.ndarray:
    mediane = np.median(valeurs)
    ecart = 1.4826 * np.median(np.abs(valeurs - mediane))
    if ecart == 0:
        return np.zeros_like(valeurs, dtype=float)
    return (valeurs - mediane) / ecart


def anomalies_du_lot(lignes: list[dict[str, Any]]) -> None:
    """Ajoute « <mesure> atypique (z=…) » aux lignes hors norme, par type de PDF."""
    for type_pdf in sorted({ligne["type_pdf"] for ligne in lignes}):
        groupe = [ligne for ligne in lignes if ligne["type_pdf"] == type_pdf]
        for mesure in MESURES_LOT:
            z = z_robustes(np.array([ligne[mesure] for ligne in groupe], dtype=float))
            for ligne, valeur in zip(groupe, z, strict=True):
                sens = "faible" if valeur < 0 else "élevée"
                if abs(valeur) > Z_ROBUSTE_MAX and SENS_SIGNALES[mesure] in ("deux", sens):
                    ligne["anomalies"].append(f"{mesure} atypique, {sens} (z={valeur:.1f})")


def auditer(documents: list[dict[str, Any]], racine: Path) -> list[dict[str, Any]]:
    lignes = []
    for document in documents:
        gris = np.asarray(Image.open(racine / document["pages"][0]["image"]).convert("L"))
        mesures = mesurer(gris)
        lignes.append(
            {
                "doc_id": document["doc_id"],
                "type_pdf": document["type_pdf"],
                "label": document["label"],
                **mesures,
                "anomalies": anomalies_absolues(mesures),
            }
        )
    anomalies_du_lot(lignes)
    return lignes


def synthese(lignes: list[dict[str, Any]]) -> dict[str, Any]:
    compte = Counter(a.split(" (")[0].split(",")[0] for ligne in lignes for a in ligne["anomalies"])
    par_type = {
        t: {
            m: {
                "mediane": float(np.median([ligne[m] for ligne in lignes if ligne["type_pdf"] == t])),
                "min": float(min(ligne[m] for ligne in lignes if ligne["type_pdf"] == t)),
                "max": float(max(ligne[m] for ligne in lignes if ligne["type_pdf"] == t)),
            }
            for m in (*MESURES_LOT, "inclinaison")
        }
        for t in sorted({ligne["type_pdf"] for ligne in lignes})
    }
    return {
        "images": len(lignes),
        "images_sans_anomalie": sum(1 for ligne in lignes if not ligne["anomalies"]),
        "anomalies_par_sorte": dict(compte.most_common()),
        "anomalies_par_label": dict(Counter(ligne["label"] for ligne in lignes if ligne["anomalies"])),
        "mesures_par_type": par_type,
        "regles": {
            "part_encre_min": PART_ENCRE_MIN,
            "marge_bord": MARGE_BORD,
            "inclinaison_max": INCLINAISON_MAX,
            "ecart_format_a4_max": ECART_FORMAT_MAX,
            "cote_min_px": COTE_MIN_PX,
            "z_robuste_max": Z_ROBUSTE_MAX,
        },
    }


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--sortie", type=Path, default=RACINE_AXE1 / "resultats" / "1_1_corpus")
    arguments = analyseur.parse_args()
    config = charger_configuration()
    documents = lire_json(config.chemin("manifeste"))["documents"]
    lignes = auditer(documents, config.racine_donnees)
    arguments.sortie.mkdir(parents=True, exist_ok=True)
    with (arguments.sortie / "audit_images_entree.csv").open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=COLONNES, extrasaction="ignore", lineterminator="\n")
        ecrivain.writeheader()
        for ligne in lignes:
            ecrivain.writerow({**ligne, "anomalies": " ; ".join(ligne["anomalies"])})
    resume = synthese(lignes)
    ecrire_json(arguments.sortie / "audit_images_entree.json", resume)
    print(f"{resume['images']} images, {resume['images_sans_anomalie']} sans anomalie ; {resume['anomalies_par_sorte']}")


if __name__ == "__main__":
    main()
