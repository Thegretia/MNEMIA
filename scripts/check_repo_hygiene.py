"""Hygiène du dépôt (contre-audit, MED-21) : pas de gros binaire ni de sorties de notebook ajoutés par erreur.

Contrôle seulement ce que la branche AJOUTE ou MODIFIE par rapport à la branche de base ; l'existant (poids publiés,
anciens notebooks) n'est pas bloqué, mais devra être allégé dès qu'il est touché.

    python scripts/check_repo_hygiene.py origin/main

* Un fichier ajouté ou modifié de plus de 2 Mo est refusé : publier les poids en « Release » GitHub et en versionner
  l'empreinte SHA-256 (voir ai-service/axe1/modeles_publies/), ou utiliser Git LFS.
* Un notebook ajouté ou modifié ne doit contenir aucune sortie de cellule (``jupyter nbconvert --clear-output`` ou
  ``nbstripout``) : les sorties alourdissent le dépôt, rendent les diffs illisibles et peuvent contenir des données.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

MAX_OCTETS = 2_000_000


def fichiers_touches(base: str) -> list[str]:
    sortie = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=AM", f"{base}...HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout
    return [ligne for ligne in sortie.splitlines() if ligne]


def sorties_de_notebook(chemin: Path) -> int:
    try:
        carnet = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    return sum(1 for cellule in carnet.get("cells", []) if cellule.get("outputs"))


def controler(fichiers: list[str], racine: Path = Path(".")) -> list[str]:
    problemes: list[str] = []
    for nom in fichiers:
        chemin = racine / nom
        if not chemin.is_file():
            continue
        taille = chemin.stat().st_size
        if taille > MAX_OCTETS:
            problemes.append(f"{nom} : {taille / 1_000_000:.1f} Mo (maximum {MAX_OCTETS / 1_000_000:.0f} Mo) ; utiliser une Release ou Git LFS")
        if chemin.suffix == ".ipynb" and (sorties := sorties_de_notebook(chemin)):
            problemes.append(f"{nom} : {sorties} cellule(s) avec sorties ; les effacer (nbstripout) avant de commiter")
    return problemes


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
    problemes = controler(fichiers_touches(base))
    for probleme in problemes:
        print(f"::error::{probleme}")
    if not problemes:
        print("Hygiène du dépôt : rien à signaler.")
    return 1 if problemes else 0


if __name__ == "__main__":
    raise SystemExit(main())
