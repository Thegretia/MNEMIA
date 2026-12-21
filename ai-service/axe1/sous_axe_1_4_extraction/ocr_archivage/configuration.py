"""Chargement de la configuration depuis un fichier YAML."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Configuration:
    graine: int
    dpi_rendu: int
    langues: str
    mode_segmentation_page: int
    mode_segmentation_zone: int
    marge_zone_pixels: int
    largeur_estimation_pixels: int
    inclinaison_maximale_degres: float
    pas_inclinaison_degres: float
    confiance_orientation_minimale: float
    seuil_caracteres_couche_texte: int
    inclure_noms_fichiers: bool
    repetitions_bootstrap: int
    niveau_confiance: float


def charger_configuration(chemin: Path) -> Configuration:
    """Lit le fichier YAML et retourne une configuration immuable."""
    brut = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    return Configuration(
        graine=int(brut["graine"]),
        dpi_rendu=int(brut["rendu"]["dpi"]),
        langues=str(brut["ocr"]["langues"]),
        mode_segmentation_page=int(brut["ocr"]["mode_segmentation_page"]),
        mode_segmentation_zone=int(brut["ocr"]["mode_segmentation_zone"]),
        marge_zone_pixels=int(brut["ocr"]["marge_zone_pixels"]),
        largeur_estimation_pixels=int(brut["pretraitement"]["largeur_estimation_pixels"]),
        inclinaison_maximale_degres=float(brut["pretraitement"]["inclinaison_maximale_degres"]),
        pas_inclinaison_degres=float(brut["pretraitement"]["pas_inclinaison_degres"]),
        confiance_orientation_minimale=float(brut["pretraitement"]["confiance_orientation_minimale"]),
        seuil_caracteres_couche_texte=int(brut["inventaire"]["seuil_caracteres_couche_texte"]),
        inclure_noms_fichiers=bool(brut["inventaire"]["inclure_noms_fichiers"]),
        repetitions_bootstrap=int(brut["evaluation"]["repetitions_bootstrap"]),
        niveau_confiance=float(brut["evaluation"]["niveau_confiance"]),
    )
