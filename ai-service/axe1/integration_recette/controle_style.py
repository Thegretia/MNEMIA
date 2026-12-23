"""Contrôle de style des livrables (règle 9 du projet).

Vérifie dans les fichiers texte : tirets longs et demi-cadratins, émojis,
flèches et coches, séparateurs décoratifs, formulations proscrites, marqueurs
TODO, gabarits à compléter ; dans le Markdown, en plus : espace insécable
avant les ponctuations hautes et virgule décimale hors code. L'option
``--corriger`` insère les espaces insécables manquantes dans le Markdown.

Usage : ``python -m integration_recette.controle_style [chemins...] [--corriger]``.
Code de sortie 1 si une violation subsiste.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

EXTENSIONS = {".py", ".md", ".txt", ".yaml", ".yml", ".cfg", ".toml", ".json", ".csv"}
IGNORES = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules", ".git"}
FICHIERS_EXCLUS = {"controle_style.py", "test_controle_style.py"}
FORMULATIONS = [
    "il est important de noter",
    "il convient de souligner",
    "dans le paysage actuel",
    "à l'ère de",
    "tirer parti",
    "plonger dans",
    "révolutionnaire",
    "holistique",
    "sans couture",
    "voici",
    "bien sûr",
    "n'hésitez pas",
    "non seulement",
]
RE_TIRETS = re.compile("[–—]")
RE_SYMBOLES = re.compile("[\U0001f300-\U0001faff☀-➿←-⇿⬀-⯿✓✔✗✘]")
RE_SEPARATEUR = re.compile(r"^\s*(#\s*)?([-=*_~#])\2{3,}\s*$")
RE_MARQUEURS = re.compile(r"\b(TODO|FIXME|XXX)\b|\[(à compléter|a completer|insérer)[^\]]*\]", re.IGNORECASE)
RE_PONCTUATION = re.compile(r"(?<=[^\s  (\[|/:])([;:?!])(?=\s|$)")
# Une seule décimale après un entier non nul désigne une section, un sous-axe ou une version (1.2, §8.5, 1.0) : la règle
# ne vise donc que les nombres en 0.x et ceux à deux décimales ou plus. « Python 3.12 » et « > 0.85 » restent distingués.
RE_DECIMALE = re.compile(r"(?<![\w.\-/])(?<!Python )(?:0\.\d+|\d+\.\d{2,})(?![\w.])")
INSECABLE = " "
FINE = " "


@dataclass(frozen=True)
class Violation:
    fichier: Path
    ligne: int
    regle: str
    extrait: str


def _prose_markdown(ligne: str) -> str:
    """Retire le code en ligne et les liens, où les règles typographiques ne s'appliquent pas."""
    ligne = re.sub(r"`[^`]*`", "", ligne)
    ligne = re.sub(r"\]\([^)]*\)", "]", ligne)
    return re.sub(r"https?://\S+", "", ligne)


def controler_fichier(chemin: Path) -> list[Violation]:
    violations: list[Violation] = []
    markdown = chemin.suffix == ".md"
    dans_code = False
    for numero, ligne in enumerate(chemin.read_text(encoding="utf-8").splitlines(), start=1):
        if markdown and ligne.strip().startswith("```"):
            dans_code = not dans_code
            continue
        if RE_TIRETS.search(ligne):
            violations.append(Violation(chemin, numero, "tiret long ou demi-cadratin", ligne.strip()[:80]))
        if RE_SYMBOLES.search(ligne):
            violations.append(Violation(chemin, numero, "émoji, flèche ou coche", ligne.strip()[:80]))
        if RE_SEPARATEUR.match(ligne) and "|" not in ligne:
            violations.append(Violation(chemin, numero, "séparateur décoratif", ligne.strip()[:80]))
        if RE_MARQUEURS.search(ligne):
            violations.append(Violation(chemin, numero, "marqueur ou gabarit à compléter", ligne.strip()[:80]))
        if chemin.suffix in {".md", ".txt", ".py"}:
            minuscule = ligne.lower()
            for formule in FORMULATIONS:
                if formule in minuscule:
                    violations.append(Violation(chemin, numero, f"formulation proscrite « {formule} »", ligne.strip()[:80]))
        if markdown and not dans_code:
            prose = _prose_markdown(ligne)
            if RE_PONCTUATION.search(prose):
                violations.append(Violation(chemin, numero, "espace insécable manquante", ligne.strip()[:80]))
            if RE_DECIMALE.search(prose) and not prose.lstrip().startswith("|---"):
                violations.append(Violation(chemin, numero, "point décimal", ligne.strip()[:80]))
    return violations


def corriger_markdown(chemin: Path) -> None:
    """Insère l'espace insécable (deux-points) ou fine (; ? !) devant les ponctuations hautes de la prose."""
    lignes = chemin.read_text(encoding="utf-8").splitlines(keepends=True)
    dans_code = False
    sortie = []
    for ligne in lignes:
        if ligne.strip().startswith("```"):
            dans_code = not dans_code
        if dans_code or ligne.strip().startswith("```"):
            sortie.append(ligne)
            continue
        morceaux = re.split(r"(`[^`]*`|\]\([^)]*\)|https?://\S+)", ligne)
        for i in range(0, len(morceaux), 2):
            morceaux[i] = re.sub(r" ([;?!])(?=\s|$)", FINE + r"\1", morceaux[i])
            morceaux[i] = re.sub(r" (:)(?=\s|$)", INSECABLE + r"\1", morceaux[i])
            morceaux[i] = re.sub(r"(?<=[^\s  (\[|/:])([;?!])(?=\s|$)", FINE + r"\1", morceaux[i])
            morceaux[i] = re.sub(r"(?<=[^\s  (\[|/:])(:)(?=\s|$)", INSECABLE + r"\1", morceaux[i])
        sortie.append("".join(morceaux))
    chemin.write_text("".join(sortie), encoding="utf-8")


def fichiers(chemins: list[Path]) -> list[Path]:
    trouves = []
    for chemin in chemins:
        candidats = [chemin] if chemin.is_file() else chemin.rglob("*")
        for f in candidats:
            if f.is_file() and f.suffix in EXTENSIONS and f.name not in FICHIERS_EXCLUS and not IGNORES & set(f.parts):
                trouves.append(f)
    return sorted(trouves)


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("chemins", nargs="*", type=Path, default=[Path(".")])
    analyseur.add_argument("--corriger", action="store_true")
    arguments = analyseur.parse_args()
    cibles = fichiers(arguments.chemins)
    if arguments.corriger:
        for f in cibles:
            if f.suffix == ".md":
                corriger_markdown(f)
    violations = [v for f in cibles for v in controler_fichier(f)]
    for v in violations:
        print(f"{v.fichier}:{v.ligne}: {v.regle}: {v.extrait}")
    print(f"{len(cibles)} fichiers contrôlés, {len(violations)} violation(s)")
    sys.exit(1 if violations else 0)


if __name__ == "__main__":
    main()
