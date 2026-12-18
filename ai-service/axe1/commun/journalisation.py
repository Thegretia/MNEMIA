"""Configuration homogène des journaux d'exécution."""

from __future__ import annotations

import logging


def configurer_journal(nom: str, niveau: int = logging.INFO) -> logging.Logger:
    logging.basicConfig(
        level=niveau,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    return logging.getLogger(nom)
