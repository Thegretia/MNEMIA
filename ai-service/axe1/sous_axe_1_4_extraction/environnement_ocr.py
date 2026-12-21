"""Préparation et diagnostic de l'environnement OCR sur CPU (Tesseract et EasyOCR).

Un temps de calcul n'a de sens que si l'on sait sur quelle machine, avec quelles
versions et quels réglages il a été obtenu. Ce module fait trois choses :

- il force l'exécution sur CPU (aucun GPU, nombre de fils fixé) ;
- il vérifie que Tesseract (binaire, version, langue française) et EasyOCR
  (paquet, PyTorch, modèles téléchargés) sont utilisables, avec un message de
  correction en français pour chaque problème ;
- il enregistre le résultat dans ``resultats/1_4_extraction/environnement_ocr.json``.

Usage : ``python -m sous_axe_1_4_extraction.environnement_ocr [--telecharger-easyocr]``.
Code de sortie 1 si Tesseract est inutilisable (EasyOCR reste facultatif).

Sous Windows, la variable d'environnement ``TESSERACT_CMD`` désigne le chemin complet de
``tesseract.exe`` lorsqu'il n'est pas dans le PATH.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import importlib.util
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Any

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import ecrire_json
from commun.journalisation import configurer_journal

journal = configurer_journal("environnement_ocr")
DOSSIER_RESULTATS = RACINE_AXE1 / "resultats" / "1_4_extraction"
# Noms observés pour EasyOCR 1.7.x avec le français ; informatif, ils ne conditionnent pas la disponibilité.
MODELES_EASYOCR_ATTENDUS = ("craft_mexican_G2.pth", "latin_g2.pth")


def forcer_cpu(fils: int) -> None:
    """Masque les GPU et fixe le nombre de fils des bibliothèques numériques.

    À appeler avant le premier import de PyTorch : les variables d'environnement
    sont lues à l'import. Si PyTorch est déjà chargé, son nombre de fils est
    ajusté directement.
    """
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    for variable in ("OMP_THREAD_LIMIT", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[variable] = str(fils)
    if "torch" in sys.modules:
        sys.modules["torch"].set_num_threads(fils)


def version_paquet(nom: str) -> str | None:
    try:
        return importlib.metadata.version(nom)
    except importlib.metadata.PackageNotFoundError:
        return None


def configurer_tesseract() -> str | None:
    """Applique ``TESSERACT_CMD`` s'il existe ; renvoie le chemin résolu du binaire ou None."""
    import pytesseract

    chemin = os.environ.get("TESSERACT_CMD")
    if chemin:
        pytesseract.pytesseract.tesseract_cmd = chemin
    return shutil.which(pytesseract.pytesseract.tesseract_cmd)


def nom_processeur() -> str:
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for ligne in cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines():
            if ligne.startswith("model name"):
                return ligne.split(":", 1)[1].strip()
    return platform.processor() or "inconnu"


def memoire_totale_go() -> float | None:
    if importlib.util.find_spec("psutil") is None:
        return None
    import psutil

    return round(psutil.virtual_memory().total / 1024**3, 1)


def diagnostiquer_tesseract(langue: str) -> dict[str, Any]:
    info: dict[str, Any] = {"disponible": False, "pytesseract": version_paquet("pytesseract"), "langue_requise": langue}
    if info["pytesseract"] is None:
        info["probleme"] = "pytesseract absent : pip install pytesseract==0.3.13"
        return info
    executable = configurer_tesseract()
    if executable is None:
        info["probleme"] = (
            "binaire tesseract introuvable : installer Tesseract 5 (Windows : installeur UB Mannheim ; "
            "Linux : apt-get install tesseract-ocr), puis l'ajouter au PATH ou définir TESSERACT_CMD"
        )
        return info
    import pytesseract

    info["executable"] = executable
    try:
        info["version"] = str(pytesseract.get_tesseract_version())
        info["langues_installees"] = sorted(pytesseract.get_languages(config=""))
    except Exception as erreur:
        info["probleme"] = f"Tesseract ne répond pas correctement : {erreur}"
        return info
    if langue not in info["langues_installees"]:
        info["probleme"] = f"données de langue « {langue} » absentes : installer tesseract-ocr-{langue} ou le fichier {langue}.traineddata"
        return info
    info["disponible"] = True
    return info


def dossier_modeles_easyocr() -> Path:
    racine = os.environ.get("EASYOCR_MODULE_PATH") or Path.home() / ".EasyOCR"
    return Path(racine) / "model"


def diagnostiquer_easyocr() -> dict[str, Any]:
    info: dict[str, Any] = {"disponible": False, "easyocr": version_paquet("easyocr"), "torch": version_paquet("torch")}
    if info["easyocr"] is None or info["torch"] is None:
        info["probleme"] = "easyocr ou torch absent : pip install easyocr==1.7.2 (PyTorch en version CPU)"
        return info
    import torch

    info["cuda_visible"] = bool(torch.cuda.is_available())
    info["fils_torch"] = torch.get_num_threads()
    dossier = dossier_modeles_easyocr()
    modeles = sorted(p.name for p in dossier.glob("*.pth")) if dossier.exists() else []
    info["dossier_modeles"] = str(dossier)
    info["modeles_trouves"] = modeles
    info["modeles_attendus"] = list(MODELES_EASYOCR_ATTENDUS)
    info["disponible"] = True
    if not modeles:
        info["avertissement"] = (
            "aucun modèle téléchargé : le premier appel les téléchargera (connexion requise, une seule fois). "
            "Lancer ce module avec --telecharger-easyocr, puis copier le dossier sur une clé USB pour les camarades."
        )
    return info


def telecharger_modeles_easyocr(langues: tuple[str, ...]) -> None:
    """Instancie le lecteur EasyOCR sur CPU, ce qui télécharge les modèles manquants."""
    import easyocr

    journal.info("téléchargement des modèles EasyOCR %s dans %s", langues, dossier_modeles_easyocr())
    easyocr.Reader(list(langues), gpu=False, verbose=True)


def diagnostic_complet(langue_tesseract: str, fils: int) -> dict[str, Any]:
    """Environnement complet : machine, Python, Tesseract, EasyOCR. Force d'abord le CPU."""
    forcer_cpu(fils)
    return {
        "machine": {
            "systeme": platform.platform(),
            "processeur": nom_processeur(),
            "coeurs_logiques": os.cpu_count(),
            "memoire_go": memoire_totale_go(),
            "gpu_utilise": False,
        },
        "python": {"version": platform.python_version(), "implementation": platform.python_implementation()},
        "reglages": {"fils": fils, "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES")},
        "tesseract": diagnostiquer_tesseract(langue_tesseract),
        "easyocr": diagnostiquer_easyocr(),
    }


def main() -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--fils", type=int, default=1, help="nombre de fils de calcul (défaut 1, pour des mesures comparables)")
    analyseur.add_argument("--telecharger-easyocr", action="store_true", help="télécharge les modèles EasyOCR (connexion requise)")
    analyseur.add_argument("--sortie", type=Path, default=DOSSIER_RESULTATS / "environnement_ocr.json")
    arguments = analyseur.parse_args()
    config = charger_configuration()
    e = config.section("extraction")
    forcer_cpu(arguments.fils)
    if arguments.telecharger_easyocr:
        telecharger_modeles_easyocr(tuple(e["langues_easyocr"]))
    diagnostic = diagnostic_complet(e["langue_tesseract"], arguments.fils)
    ecrire_json(arguments.sortie, diagnostic)
    for moteur in ("tesseract", "easyocr"):
        d = diagnostic[moteur]
        etat = "prêt" if d["disponible"] else "INDISPONIBLE"
        journal.info("%s : %s", moteur, etat)
        for cle in ("probleme", "avertissement"):
            if cle in d:
                journal.warning("%s : %s", moteur, d[cle])
    journal.info("diagnostic écrit dans %s", arguments.sortie)
    return 0 if diagnostic["tesseract"]["disponible"] else 1


if __name__ == "__main__":
    sys.exit(main())
