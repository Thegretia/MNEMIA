"""Normalisation des champs extraits, sans invention.

Chaque fonction reçoit le texte brut d'une zone et renvoie la valeur
normalisée ; le texte brut est conservé à côté dans extraction.json. Une
valeur qui ne peut pas être établie est laissée vide.
"""

from __future__ import annotations

import re
import unicodedata

RE_ANNEE = re.compile(r"(?<![0-9])(19[0-9]{2}|20[0-9]{2})(?![0-9])")
RE_TITRE_PERSONNE = re.compile(r"^(professeur|docteur|pr|dr|prof|m|mme|mlle|monsieur|madame)\.?\s+", flags=re.IGNORECASE)
RE_LIBELLE = re.compile(
    r"^(présenté par|presente par|par|rédigé par|redige par|auteurs?|sous la direction de|encadrants?|"
    r"encadré par|encadre par|directeur de mémoire|directeur de memoire)\s*:?\s*",
    flags=re.IGNORECASE,
)


def espaces(texte: str) -> str:
    return " ".join(unicodedata.normalize("NFC", texte).split())


def normaliser_theme(brut: str) -> str:
    """Lignes du titre jointes par une espace ; aucune correction orthographique."""
    return espaces(brut)


def normaliser_personnes(brut: str) -> list[str]:
    """Une personne par ligne ; titres et grade (après la virgule) retirés, ordre conservé."""
    personnes = []
    for ligne in brut.splitlines():
        ligne = RE_LIBELLE.sub("", espaces(ligne))
        ligne = ligne.split(",")[0]
        ligne = RE_TITRE_PERSONNE.sub("", ligne).strip(" .;:-")
        if len(ligne) >= 3:
            personnes.append(ligne)
    return personnes


def normaliser_annee(brut: str) -> str:
    """Année de soutenance : la dernière année citée (2019 pour « 2018-2019 »), sinon vide."""
    annees = RE_ANNEE.findall(brut)
    return annees[-1] if annees else ""


def normaliser_resume(lignes: list[str]) -> str:
    """Copie exacte du paragraphe : les retours à la ligne de mise en page deviennent des espaces."""
    return espaces(" ".join(lignes))
