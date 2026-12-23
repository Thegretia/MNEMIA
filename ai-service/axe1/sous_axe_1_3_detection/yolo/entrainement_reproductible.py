"""Entraînement reproductible de YOLOv8n : environnement décrit, journal écrit, reprise automatique.

    python -m sous_axe_1_3_detection.yolo.entrainement_reproductible --data <data.yaml> --project <dossier>

La commande se lance depuis ai-service/axe1. Le dossier d'exécution ``<project>/<name>`` reçoit
``environnement.json`` (versions, matériel, empreintes de la configuration et des données),
``entrainement.log`` et les points de contrôle d'Ultralytics. Si ``weights/last.pt`` existe déjà,
l'entraînement reprend où il s'est arrêté, sauf avec ``--nouvel-entrainement``.

Licence : YOLOv8 et Ultralytics sont sous AGPL-3.0 (voir docs/licences.md).
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import logging
import os
import platform
import shutil
import time
from pathlib import Path
from typing import Any

import yaml

from commun.journalisation import configurer_journal
from sous_axe_1_3_detection.yolo.train_yolo import sha256

RACINE_AXE1 = Path(__file__).resolve().parents[2]
FORMAT_JOURNAL = "%(asctime)s %(levelname)s %(name)s %(message)s"
journal = configurer_journal("entrainement_yolo")


def version_paquet(nom: str) -> str | None:
    try:
        return importlib.metadata.version(nom)
    except importlib.metadata.PackageNotFoundError:
        return None


def processeur() -> str:
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for ligne in cpuinfo.read_text(encoding="utf-8").splitlines():
            if ligne.startswith("model name"):
                return ligne.split(":", 1)[1].strip()
    return platform.processor() or "inconnu"


def informations_torch() -> dict[str, Any]:
    """Version de PyTorch et état du GPU ; vide de valeurs si PyTorch n'est pas installé."""
    try:
        import torch
    except ImportError:
        return {"torch": None, "cuda_disponible": False, "gpu": None, "version_cuda": None}
    cuda = bool(torch.cuda.is_available())
    return {
        "torch": torch.__version__,
        "cuda_disponible": cuda,
        "gpu": torch.cuda.get_device_name(0) if cuda else None,
        "version_cuda": torch.version.cuda,
    }


def decrire_environnement() -> dict[str, Any]:
    return {
        "python": platform.python_version(),
        "plateforme": platform.platform(),
        "processeur": processeur(),
        "coeurs_logiques": os.cpu_count(),
        "ultralytics": version_paquet("ultralytics"),
        "numpy": version_paquet("numpy"),
        **informations_torch(),
    }


def choisir_peripherique(demande: str | None, cuda_disponible: bool) -> str:
    """Un GPU demandé mais absent est une erreur : un repli silencieux sur le CPU fausserait la durée mesurée."""
    if demande is None:
        return "0" if cuda_disponible else "cpu"
    if demande != "cpu" and not cuda_disponible:
        raise SystemExit(f"périphérique {demande} demandé mais aucun GPU CUDA n'est disponible")
    return demande


def trouver_point_de_reprise(dossier_execution: Path) -> Path | None:
    dernier = dossier_execution / "weights" / "last.pt"
    return dernier if dernier.is_file() else None


def charger_reglages(chemin: Path, surcharges: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Renvoie le nom du modèle de départ et les réglages, après application des surcharges non nulles."""
    reglages = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    modele = reglages.pop("model", "yolov8n.pt")
    reglages.update({cle: valeur for cle, valeur in surcharges.items() if valeur is not None})
    return modele, reglages


def attacher_journal_fichier(chemin: Path) -> None:
    """Écrit le journal de ce script et celui d'Ultralytics (qui ne se propage pas) dans le même fichier."""
    gestionnaire = logging.FileHandler(chemin, encoding="utf-8")
    gestionnaire.setFormatter(logging.Formatter(FORMAT_JOURNAL, datefmt="%Y-%m-%dT%H:%M:%S"))
    logging.getLogger().addHandler(gestionnaire)
    logging.getLogger("ultralytics").addHandler(gestionnaire)


def lire_arguments() -> argparse.Namespace:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--config", type=Path, default=RACINE_AXE1 / "configs" / "yolo.yaml")
    analyseur.add_argument("--data", type=Path, required=True, help="data.yaml produit par contract_to_yolo.py")
    analyseur.add_argument("--project", type=Path, required=True, help="dossier des exécutions (Drive sur Colab)")
    analyseur.add_argument("--name", default="yolov8n_zones")
    analyseur.add_argument("--device", default=None, help="0 pour le GPU, cpu sinon ; défaut : GPU s'il existe")
    analyseur.add_argument("--imgsz", type=int)
    analyseur.add_argument("--epochs", type=int)
    analyseur.add_argument("--batch", type=int)
    analyseur.add_argument("--seed", type=int)
    analyseur.add_argument("--nouvel-entrainement", action="store_true", help="ignorer un last.pt existant")
    analyseur.add_argument("--poids-sortie", type=Path, help="copie des meilleurs poids, avec leur SHA-256")
    return analyseur.parse_args()


def main() -> None:
    a = lire_arguments()
    from ultralytics import YOLO  # import tardif : --help fonctionne sans ultralytics

    dossier = (a.project / a.name).resolve()
    dossier.mkdir(parents=True, exist_ok=True)
    attacher_journal_fichier(dossier / "entrainement.log")
    environnement = decrire_environnement()
    peripherique = choisir_peripherique(a.device, environnement["cuda_disponible"])
    modele, reglages = charger_reglages(
        a.config, {"imgsz": a.imgsz, "epochs": a.epochs, "batch": a.batch, "seed": a.seed, "device": peripherique}
    )
    manifeste = {
        **environnement,
        "peripherique": peripherique,
        "modele_depart": modele,
        "reglages": reglages,
        "sha256_configuration": sha256(a.config),
        "sha256_data_yaml": sha256(a.data),
    }
    (dossier / "environnement.json").write_text(json.dumps(manifeste, indent=2, ensure_ascii=False), encoding="utf-8")
    journal.info("environnement : %s", json.dumps(environnement, ensure_ascii=False))
    reprise = None if a.nouvel_entrainement else trouver_point_de_reprise(dossier)
    debut = time.monotonic()
    if reprise is not None:
        journal.info("reprise depuis %s", reprise)
        YOLO(str(reprise)).train(resume=True)
    else:
        journal.info("nouvel entraînement : modèle %s, réglages %s", modele, reglages)
        YOLO(modele).train(data=str(a.data.resolve()), project=str(a.project.resolve()), name=a.name, exist_ok=True, **reglages)
    duree = time.monotonic() - debut
    meilleur = dossier / "weights" / "best.pt"
    journal.info("durée de cette session : %.0f s", duree)
    if a.poids_sortie is not None and meilleur.is_file():
        a.poids_sortie.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(meilleur, a.poids_sortie)
        empreinte = sha256(a.poids_sortie)
        a.poids_sortie.with_name(a.poids_sortie.name + ".sha256").write_text(empreinte + "\n", encoding="utf-8")
        journal.info("poids copiés vers %s, SHA-256 %s", a.poids_sortie, empreinte)


if __name__ == "__main__":
    main()
