"""Normalisation des noms de personnes pour les comparaisons et la déduplication."""

import unicodedata


def normalize_person_name(full_name: str) -> str:
    """Minuscules, sans accents ni espaces superflus : « Dr  Éric NANA » → « dr eric nana »."""
    decomposed = unicodedata.normalize("NFKD", full_name)
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(without_accents.casefold().split())
