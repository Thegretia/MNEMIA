"""Normalisation des noms de personnes pour les comparaisons et la déduplication."""

from backend.domain.text import normalize_text


def normalize_person_name(full_name: str) -> str:
    """Valeur à écrire dans ``people.normalized_name`` : « Dr  Éric NANA » → « dr eric nana ».

    C'est la normalisation de la recherche (``docs/contrat-donnees.md``) : écrite autrement,
    la personne serait introuvable.
    """
    # Même plafond que la colonne people.normalized_name (180) : jamais d'erreur SQL sur un nom très long.
    return normalize_text(full_name)[:180].strip()
