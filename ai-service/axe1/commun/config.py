"""Chargement de la configuration et résolution des chemins de données."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

RACINE_AXE1 = Path(__file__).resolve().parents[1]
RACINE_DEPOT = RACINE_AXE1.parents[1]
FICHIER_CONFIG_DEFAUT = RACINE_AXE1 / "configs" / "axe1.yaml"
VARIABLE_DONNEES = "MNEMIA_AXE1_DONNEES"


@dataclass(frozen=True)
class Configuration:
    """Configuration chargée, avec accès aux chemins absolus sous la racine des données."""

    brute: dict[str, Any]
    racine_donnees: Path

    def section(self, nom: str) -> dict[str, Any]:
        return dict(self.brute[nom])

    def chemin(self, cle: str) -> Path:
        """Chemin absolu d'une entrée de la section ``chemins``."""
        return self.racine_donnees / self.brute["chemins"][cle]

    def chemin_boucle(self, cle: str) -> Path:
        return self.racine_donnees / self.brute["boucle"][cle]


def charger_configuration(fichier: Path | None = None) -> Configuration:
    """Lit le fichier YAML et fixe la racine des données (variable d'environnement prioritaire)."""
    fichier = fichier or FICHIER_CONFIG_DEFAUT
    with fichier.open(encoding="utf-8") as flux:
        brute = yaml.safe_load(flux)
    racine = os.environ.get(VARIABLE_DONNEES)
    racine_donnees = Path(racine) if racine else RACINE_DEPOT / "data" / "axe1"
    return Configuration(brute=brute, racine_donnees=racine_donnees.resolve())
