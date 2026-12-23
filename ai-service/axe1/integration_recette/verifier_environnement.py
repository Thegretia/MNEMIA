"""Environnement et reproductibilité des essais (tâche J2 de NGETCHOU).

Trois contrôles :

1. versions : chaque paquet épinglé dans ``requirements.txt`` de l'axe comparé
   à la version installée ; conflits avec le ``requirements.txt`` de la racine
   du dépôt (même paquet à deux versions, ou deux variantes d'OpenCV) ;
2. matériel : Python, GPU visible par PyTorch, nombre de fils, Tesseract ;
3. reproductibilité : deux entraînements du GRU avec la même graine sur un
   petit jeu fixe doivent rendre exactement les mêmes scores, et une autre
   graine des scores différents.

Usage, depuis ``ai-service/axe1`` :
    python -m integration_recette.verifier_environnement [--sortie environnement.json] [--strict]
``--strict`` : code de sortie 1 si une version installée diffère de l'épinglage.
"""

from __future__ import annotations

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from importlib import metadata
from pathlib import Path
from typing import Any

import numpy as np

from commun.config import RACINE_AXE1, RACINE_DEPOT
from commun.fichiers_json import ecrire_json

MOTIF_EPINGLE = re.compile(r"^\s*([A-Za-z0-9_.\-\[\]]+)\s*==\s*([^\s#;]+)")
VARIANTES_OPENCV = {"opencv-python", "opencv-python-headless", "opencv-contrib-python", "opencv-contrib-python-headless"}


def nom_canonique(nom: str) -> str:
    return re.sub(r"[-_.]+", "-", nom.split("[")[0]).lower()


def lire_epinglages(chemin: Path) -> dict[str, str]:
    """Paquets épinglés (``nom==version``) d'un fichier requirements, sans suivre les ``-r``."""
    epingles: dict[str, str] = {}
    if not chemin.is_file():
        return epingles
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        trouve = MOTIF_EPINGLE.match(ligne)
        if trouve:
            epingles[nom_canonique(trouve.group(1))] = trouve.group(2)
    return epingles


def version_installee(nom: str) -> str | None:
    try:
        return metadata.version(nom)
    except metadata.PackageNotFoundError:
        return None


def comparer_versions(epingles: dict[str, str], installe: Callable[[str], str | None] = version_installee) -> list[dict[str, Any]]:
    lignes = []
    for nom, attendue in sorted(epingles.items()):
        presente = installe(nom)
        statut = "absent" if presente is None else ("ok" if presente.split("+")[0] == attendue else "different")
        lignes.append({"paquet": nom, "epinglee": attendue, "installee": presente, "statut": statut})
    return lignes


def conflits(axe: dict[str, str], racine: dict[str, str], installe: Callable[[str], str | None] = version_installee) -> list[str]:
    messages = [
        f"{nom} : {version} dans l'axe, {racine[nom]} à la racine"
        for nom, version in sorted(axe.items())
        if nom in racine and racine[nom] != version
    ]
    opencv_declares = sorted((set(axe) | set(racine)) & VARIANTES_OPENCV)
    if len(opencv_declares) > 1:
        messages.append(f"OpenCV déclaré sous {len(opencv_declares)} paquets ({', '.join(opencv_declares)}) : un seul module cv2 chargé")
    opencv_installes = sorted(n for n in VARIANTES_OPENCV if installe(n) is not None)
    if len(opencv_installes) > 1:
        messages.append(f"OpenCV installé sous {len(opencv_installes)} paquets ({', '.join(opencv_installes)}) : à réduire à un seul")
    return messages


def materiel() -> dict[str, Any]:
    infos: dict[str, Any] = {
        "python": platform.python_version(),
        "systeme": platform.platform(),
        "processeurs": os.cpu_count(),
    }
    try:
        import torch

        infos["torch"] = torch.__version__
        infos["gpu"] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
        infos["fils_torch"] = torch.get_num_threads()
    except ImportError:
        infos["torch"] = None
    tesseract = shutil.which("tesseract")
    if tesseract:
        sortie = subprocess.run([tesseract, "--version"], capture_output=True, text=True, check=False)
        infos["tesseract"] = (sortie.stdout or sortie.stderr).splitlines()[0] if (sortie.stdout or sortie.stderr) else "?"
    else:
        infos["tesseract"] = None
    return infos


def scores_gru(graine: int) -> np.ndarray:
    """Petit entraînement complet du GRU de l'axe (quelques secondes sur CPU)."""
    from sous_axe_1_2_classification.modeles import ModeleGRU

    textes = [
        "mémoire de fin d'études présenté par encadreur année académique",
        "mémoire de master soutenu par sous la direction de",
        "rapport de stage effectué à entreprise maître de stage",
        "projet tutoré groupe application rapport final",
    ] * 6
    y = np.array([1, 1, 0, 0] * 6)
    parametres = {
        "taille_vocabulaire": 200,
        "dimension_plongement": 16,
        "dimension_cachee": 16,
        "longueur_sequence": 16,
        "epoques_gru": 3,
        "lot": 8,
        "taux_apprentissage_gru": 0.01,
    }
    modele = ModeleGRU(parametres, graine)
    modele.entrainer(np.zeros((len(textes), 1)), textes, y)
    return modele.predire(np.zeros((len(textes), 1)), textes)


def reproductibilite(graine: int = 11) -> dict[str, Any]:
    a, b, c = scores_gru(graine), scores_gru(graine), scores_gru(graine + 1)
    return {
        "graine": graine,
        "meme_graine_identique": bool(np.array_equal(a, b)),
        "ecart_max_meme_graine": float(np.max(np.abs(a - b))),
        "autre_graine_differente": bool(not np.array_equal(a, c)),
    }


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--sortie", type=Path)
    analyseur.add_argument("--strict", action="store_true")
    arguments = analyseur.parse_args(argv)
    axe = lire_epinglages(RACINE_AXE1 / "requirements.txt")
    racine = lire_epinglages(RACINE_DEPOT / "requirements.txt")
    versions = comparer_versions(axe)
    infos, ecarts = materiel(), [v for v in versions if v["statut"] != "ok"]
    messages, repro = conflits(axe, racine), reproductibilite()
    rapport = {"materiel": infos, "versions": versions, "ecarts": ecarts, "conflits_racine_axe": messages, "reproductibilite": repro}
    if arguments.sortie:
        ecrire_json(arguments.sortie, rapport)
    print(f"Python {infos['python']}, torch {infos.get('torch')}, GPU {infos.get('gpu')}")
    print(f"Versions : {sum(v['statut'] == 'ok' for v in versions)}/{len(versions)} conformes")
    for v in ecarts:
        print(f"  {v['paquet']} : épinglé {v['epinglee']}, installé {v['installee']}")
    for message in messages:
        print(f"  conflit : {message}")
    print(f"Reproductibilité : {repro}")
    echec = not repro["meme_graine_identique"] or (arguments.strict and bool(ecarts))
    return 1 if echec else 0


if __name__ == "__main__":
    sys.exit(main())
