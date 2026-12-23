"""Essai du service sur un fichier : ``python -m mnemia_axe1 memoire.pdf`` affiche le résultat rendu au backend."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from mnemia_axe1 import get_service


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("fichier", type=Path)
    analyseur.add_argument("--pages", action="store_true", help="texte page par page, pour l'index du chatbot")
    arguments = analyseur.parse_args()
    service, contenu = get_service(), arguments.fichier.read_bytes()
    resultat = service.read_pages(contenu) if arguments.pages else service.process(contenu, filename=arguments.fichier.name)
    print(json.dumps(resultat, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
