"""Configuration homogène des journaux d'exécution."""

from __future__ import annotations

import logging

# Mis à False par le paquet mnemia_axe1 : une bibliothèque ne règle pas les journaux de l'application qui l'appelle.
REGLER_RACINE = True


def configurer_journal(nom: str, niveau: int = logging.INFO) -> logging.Logger:
    if REGLER_RACINE:
        logging.basicConfig(
            level=niveau,
            format="%(asctime)s %(levelname)s %(name)s %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
    return logging.getLogger(nom)
