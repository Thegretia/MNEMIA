"""Benchmark reproductible du temps OCR sur CPU : Tesseract et EasyOCR sur les mêmes images.

    python -m sous_axe_1_4_extraction.benchmark_ocr --images <dossier de pages PNG> --coeurs 2

Chaque image est une page. Pour chaque moteur, une phase d'échauffement (chargement des modèles,
caches) est écartée, puis chaque image est lue plusieurs fois. Le temps retenu pour une image est la
médiane de ses répétitions ; la synthèse porte sur ces médianes. Le temps CPU compte le processus et
ses sous-processus (Tesseract). Sous Linux, ``taskset -c 0,1`` en préfixe fixe les cœurs de façon stricte.
"""

from __future__ import annotations

import argparse
import os
import platform
import random
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from commun.pretraitement_image import VARIANTES
from commun.statistiques import resumer
from sous_axe_1_4_extraction.extraire import temps_cpu
from sous_axe_1_4_extraction.ocr import MoteurOCR, creer_moteur

DOSSIER = RACINE_AXE1 / "resultats" / "1_4_extraction"
journal = configurer_journal("benchmark_ocr")


def selectionner_images(dossier: Path, limite: int | None, graine: int) -> list[Path]:
    """Liste triée des PNG ; un tirage sans remise de graine fixe si ``limite`` est plus petit que le dossier."""
    chemins = sorted(dossier.glob("*.png"))
    if limite is not None and limite < len(chemins):
        chemins = sorted(random.Random(graine).sample(chemins, limite))
    return chemins


def charger_image(chemin: Path, variante: str) -> np.ndarray:
    gris = cv2.imread(str(chemin), cv2.IMREAD_GRAYSCALE)
    if gris is None:
        raise ValueError(f"image illisible : {chemin}")
    return VARIANTES[variante](gris)


def mesurer(moteur: MoteurOCR, images: list[np.ndarray], repetitions: int, echauffement: int) -> list[dict[str, list[float]]]:
    """Temps CPU et temps écoulé de chaque image, une valeur par répétition."""
    for image in images[:echauffement]:
        moteur.reconnaitre(image)
    mesures: list[dict[str, list[float]]] = []
    for image in images:
        cpu: list[float] = []
        ecoule: list[float] = []
        for _ in range(repetitions):
            debut_cpu, debut = temps_cpu(), time.perf_counter()
            moteur.reconnaitre(image)
            cpu.append(temps_cpu() - debut_cpu)
            ecoule.append(time.perf_counter() - debut)
        mesures.append({"cpu_s": cpu, "ecoule_s": ecoule})
    return mesures


def synthese(mesures: list[dict[str, list[float]]]) -> dict[str, Any]:
    """Synthèse sur les médianes par image, plus la dispersion entre répétitions d'une même image."""
    medianes_cpu = [float(np.median(m["cpu_s"])) for m in mesures]
    medianes_ecoule = [float(np.median(m["ecoule_s"])) for m in mesures]
    dispersions = [float(np.std(m["cpu_s"]) / np.mean(m["cpu_s"])) for m in mesures if len(m["cpu_s"]) > 1 and np.mean(m["cpu_s"]) > 0]
    return {
        "n_images": len(mesures),
        "cpu_s_par_page": resumer(medianes_cpu).__dict__,
        "cpu_s_par_page_mediane": float(np.median(medianes_cpu)),
        "cpu_s_par_page_max": float(np.max(medianes_cpu)),
        "ecoule_s_par_page": resumer(medianes_ecoule).__dict__,
        "dispersion_relative_entre_repetitions": float(np.mean(dispersions)) if dispersions else None,
    }


def limiter_fils(coeurs: int) -> None:
    os.environ["OMP_THREAD_LIMIT"] = str(coeurs)
    try:
        import torch
    except ImportError:
        return
    torch.set_num_threads(coeurs)


def environnement(coeurs: int) -> dict[str, Any]:
    import pytesseract

    return {
        "python": platform.python_version(),
        "plateforme": platform.platform(),
        "coeurs_logiques": os.cpu_count(),
        "fils_demandes": coeurs,
        "tesseract": str(pytesseract.get_tesseract_version()),
        "opencv": cv2.__version__,
    }


def lire_arguments() -> argparse.Namespace:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--images", type=Path, required=True, help="dossier de pages PNG déjà rendues")
    analyseur.add_argument("--moteurs", nargs="+", default=["tesseract", "easyocr"], choices=["tesseract", "easyocr"])
    analyseur.add_argument("--coeurs", type=int, default=2)
    analyseur.add_argument("--repetitions", type=int, default=3)
    analyseur.add_argument("--echauffement", type=int, default=2)
    analyseur.add_argument("--limite", type=int, help="nombre de pages tirées au hasard (graine du projet)")
    analyseur.add_argument("--pretraitement", help="variante de commun.pretraitement_image ; défaut : celle retenue")
    analyseur.add_argument("--sortie", type=Path, default=DOSSIER / "benchmark_ocr.json")
    return analyseur.parse_args()


def main() -> None:
    a = lire_arguments()
    config = charger_configuration()
    variante = a.pretraitement or lire_json(DOSSIER / "pretraitement_decision.json")["retenue"]
    chemins = selectionner_images(a.images, a.limite, config.section("projet")["graine_globale"])
    if not chemins:
        raise SystemExit(f"aucune image PNG dans {a.images}")
    limiter_fils(a.coeurs)
    images = [charger_image(c, variante) for c in chemins]
    e = config.section("extraction")
    resultats: dict[str, Any] = {
        "environnement": environnement(a.coeurs),
        "protocole": {
            "n_images": len(images),
            "repetitions": a.repetitions,
            "echauffement": a.echauffement,
            "pretraitement": variante,
            "taille_mediane_pixels": [int(np.median([i.shape[1] for i in images])), int(np.median([i.shape[0] for i in images]))],
            "psm_tesseract": e["psm_tesseract"],
            "langue_tesseract": e["langue_tesseract"],
        },
        "moteurs": {},
    }
    for nom in a.moteurs:
        moteur = creer_moteur(nom, e["langue_tesseract"], e["psm_tesseract"], tuple(e["langues_easyocr"]))
        mesures = mesurer(moteur, images, a.repetitions, a.echauffement)
        resultats["moteurs"][nom] = synthese(mesures)
        journal.info("%s : %.3f s CPU par page en moyenne", nom, resultats["moteurs"][nom]["cpu_s_par_page"]["moyenne"])
    ecrire_json(a.sortie, resultats)


if __name__ == "__main__":
    main()
