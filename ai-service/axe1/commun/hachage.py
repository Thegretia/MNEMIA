"""Empreintes SHA-256 de fichiers et de manifestes."""

from __future__ import annotations

import hashlib
from pathlib import Path

TAILLE_BLOC = 1 << 20


def sha256_fichier(chemin: Path) -> str:
    empreinte = hashlib.sha256()
    with chemin.open("rb") as flux:
        for bloc in iter(lambda: flux.read(TAILLE_BLOC), b""):
            empreinte.update(bloc)
    return empreinte.hexdigest()


def sha256_texte(texte: str) -> str:
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def ecrire_sha256sums(fichiers: list[Path], racine: Path, sortie: Path) -> None:
    """Écrit un fichier au format de ``sha256sum`` (chemins relatifs à ``racine``)."""
    lignes = [f"{sha256_fichier(f)}  {f.relative_to(racine).as_posix()}" for f in sorted(fichiers)]
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text("\n".join(lignes) + "\n", encoding="utf-8")


def verifier_sha256sums(fichier_sommes: Path, racine: Path) -> list[str]:
    """Renvoie la liste des fichiers absents ou dont l'empreinte diffère."""
    anomalies = []
    for ligne in fichier_sommes.read_text(encoding="utf-8").splitlines():
        attendu, nom = ligne.split("  ", 1)
        chemin = racine / nom
        if not chemin.exists() or sha256_fichier(chemin) != attendu:
            anomalies.append(nom)
    return anomalies
