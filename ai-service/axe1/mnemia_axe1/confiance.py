"""Confiance affichée au personnel : probabilité estimée que le champ soit exact.

La chaîne donne une confiance de lecture : celle de Tesseract, ou 1 pour un texte natif. Un texte natif se lit sans
faute, mais il peut avoir été pris au mauvais endroit : 1 ne veut pas dire que le champ est juste. ``fiabilite``
combine le champ, le support, la confiance de lecture et les anomalies visibles dans la valeur, avec les coefficients de
``configs/confiance.yaml``, estimés sur de vrais mémoires (``donnees_reelles/calibrer_confiance.py``).
"""

from __future__ import annotations

import math
import re
from datetime import date
from functools import lru_cache
from typing import Any

import yaml

from commun.config import RACINE_AXE1

FICHIER = RACINE_AXE1 / "configs" / "confiance.yaml"
CHAMPS_CALIBRES = ("theme", "authors", "supervisors", "year")
LIBELLE_RESTANT = re.compile(
    r"\b(encadr\w+|superviseur|pr[ée]sent[ée] par|r[ée]dig[ée] par|sous la direction|ann[ée]e acad[ée]mique|matricule)\b", re.I
)
MOTS_THEME_MIN, CARACTERES_RESUME_MIN = 3, 200
MOTS_NOM_MAX, PERSONNES_MAX = 6, 8
PREMIERE_ANNEE = 1990


@lru_cache(maxsize=1)
def parametres() -> dict[str, Any]:
    return dict(yaml.safe_load(FICHIER.read_text(encoding="utf-8")))


def signaux(champ: str, valeur: Any) -> list[dict[str, str]]:
    """Anomalies visibles sans connaître la vérité. ``valeur`` est au format du backend."""
    trouves: list[tuple[str, str]] = []
    if not valeur:
        return []
    if champ == "theme":
        if len(re.findall(r"\w{2,}", valeur)) < MOTS_THEME_MIN:
            trouves.append(("theme_too_short", "Thème très court : il est peut-être incomplet."))
        if LIBELLE_RESTANT.search(valeur):
            trouves.append(("label_in_value", "Le thème contient un autre élément de la page de garde."))
    elif champ in ("authors", "supervisors"):
        noms = [p["full_name"] for p in valeur]
        if any(len(n.split()) < 2 for n in noms):
            trouves.append(("single_word_name", "Un nom n'a qu'un mot : il est peut-être coupé."))
        if any(len(n.split()) > MOTS_NOM_MAX or LIBELLE_RESTANT.search(n) for n in noms):
            trouves.append(("unlikely_name", "Un nom est trop long ou contient un libellé."))
        if len(noms) > PERSONNES_MAX:
            trouves.append(("too_many_people", "Nombre de personnes inhabituel."))
    elif champ == "year":
        if not PREMIERE_ANNEE <= valeur <= date.today().year + 1:
            trouves.append(("unlikely_year", "Année peu vraisemblable."))
    elif champ == "abstract" and len(valeur) < CARACTERES_RESUME_MIN:
        trouves.append(("abstract_too_short", "Résumé très court : il est peut-être incomplet."))
    return [{"code": code, "message": message} for code, message in trouves]


def variables(champ: str, support: str, lecture: float | None, origine: str | None, nb_alertes: int) -> dict[str, float]:
    """Entrées du modèle, partagées entre la calibration et le service."""
    return {
        **{f"champ_{c}": float(champ == c) for c in CHAMPS_CALIBRES},
        "scan": float(support == "scan"),
        "doute_lecture": 1.0 - float(lecture if lecture is not None else 0.0) if support == "scan" else 0.0,
        "sans_libelle": float(origine not in ("libelle", "annee_lue")),
        "alertes": float(min(nb_alertes, 2)),
    }


def fiabilite(
    champ: str, valeur: Any, support: str, lecture: float | None, origine: str | None, alertes: list[dict[str, str]]
) -> float | None:
    """Entre 0 et 1 ; None pour un champ vide : il n'y a rien à juger."""
    if not valeur:
        return None
    p = parametres()
    if champ not in CHAMPS_CALIBRES:
        # Résumé : aucune vérité annotée sur un nombre suffisant de documents ; valeur prudente, non calibrée.
        base = float(p["resume"]["base"]) * float(lecture if lecture is not None else 1.0)
        return round(base * float(p["resume"]["facteur_alerte"]) ** len(alertes), 4)
    v = variables(champ, support, lecture, origine, len(alertes))
    somme = float(p["constante"]) + sum(float(p["coefficients"][nom]) * x for nom, x in v.items())
    return round(1.0 / (1.0 + math.exp(-somme)), 4)


def etat(valeur: Any, confiance: float | None) -> str:
    """États de l'écran de revue : ``vide``, ``incertain`` ou ``detecte``."""
    if not valeur:
        return "vide"
    return "detecte" if confiance is not None and confiance >= float(parametres()["seuil_incertain"]) else "incertain"
