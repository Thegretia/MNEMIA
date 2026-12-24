"""Cohérence visuelle des couvertures (tâche J1 de NOUMEDEM MEGNIKENG Nerge, portée sur les pages de la chaîne).

Contrôle chaque image de couverture : orientation, proportions A4, page quasi vide, contraste, doublon visuel
(empreinte moyenne 8 x 8). Il ne modifie aucune image et ne remplace pas ``doublons.py``, qui compare le texte :
c'est un contrôle rapide avant une annotation ou un entraînement, utile aussi sur de vraies pages.

Usage, depuis ``ai-service/axe1`` :
    python -m sous_axe_1_1_corpus.controles.coherence_couvertures --images <dossier> [--sortie bilan.json]
Sans ``--images``, les couvertures du développement de la chaîne sont contrôlées. Code de sortie 1 si une image
est illisible, en paysage ou quasi vide.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from commun.corpus import charger_corpus
from commun.fichiers_json import ecrire_json

RATIO_A4 = 210 / 297
TOLERANCE_RATIO = 0.03
PART_BLANCHE_MAX = 0.995
CONTRASTE_MIN = 15.0
EXTENSIONS = {".png", ".jpg", ".jpeg"}
BLOQUANTES = {"illisible", "paysage", "quasi_vide"}


def empreinte_moyenne(image: Image.Image, cote: int = 8) -> str:
    """Empreinte visuelle : un bit par case, à 1 si la case est plus claire que la moyenne."""
    gris = np.asarray(image.convert("L").resize((cote, cote)), dtype=np.float32)
    return "".join("1" if v else "0" for v in (gris > gris.mean()).flatten())


def anomalies(image: Image.Image) -> list[str]:
    gris = np.asarray(image.convert("L"), dtype=np.float32)
    trouvees = []
    if image.width > image.height:
        trouvees.append("paysage")
    elif abs(image.width / image.height - RATIO_A4) / RATIO_A4 > TOLERANCE_RATIO:
        trouvees.append("proportions_hors_a4")
    if float((gris > 245).mean()) > PART_BLANCHE_MAX:
        trouvees.append("quasi_vide")
    if float(gris.std()) < CONTRASTE_MIN:
        trouvees.append("contraste_faible")
    return trouvees


def controler(images: list[Path]) -> dict[str, Any]:
    """Bilan : effectif de chaque anomalie, identifiants concernés, groupes de couvertures visuellement identiques."""
    par_anomalie: dict[str, list[str]] = defaultdict(list)
    par_empreinte: dict[str, list[str]] = defaultdict(list)
    dimensions: Counter[str] = Counter()
    for chemin in images:
        try:
            with Image.open(chemin) as fichier:
                image = fichier.convert("RGB")
        except Exception:  # fichier corrompu : signalé, le contrôle continue
            par_anomalie["illisible"].append(chemin.stem)
            continue
        dimensions[f"{image.width}x{image.height}"] += 1
        for nom in anomalies(image):
            par_anomalie[nom].append(chemin.stem)
        par_empreinte[empreinte_moyenne(image)].append(chemin.stem)
    groupes = [g for g in par_empreinte.values() if len(g) > 1]
    return {
        "images": len(images),
        "dimensions": dict(dimensions.most_common(10)),
        "anomalies": {nom: len(ids) for nom, ids in sorted(par_anomalie.items())},
        "identifiants": {nom: ids[:20] for nom, ids in sorted(par_anomalie.items())},
        "groupes_visuellement_proches": len(groupes),
        "images_dans_un_groupe": sum(len(g) for g in groupes),
        "conforme": not BLOQUANTES & set(par_anomalie),
    }


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--images", type=Path)
    analyseur.add_argument("--sortie", type=Path)
    a = analyseur.parse_args(argv)
    fichiers = a.images.rglob("*") if a.images else (d.page1 for d in charger_corpus())
    images = sorted(p for p in fichiers if p.suffix.lower() in EXTENSIONS)
    bilan = controler(images)
    if a.sortie:
        ecrire_json(a.sortie, bilan)
    print({k: v for k, v in bilan.items() if k != "identifiants"})
    return 0 if bilan["conforme"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
