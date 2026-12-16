"""Types de champs texte nettoyés, partagés par les contrats d’administration."""

from typing import Annotated

from pydantic import AfterValidator


def clean_text(value: str | None) -> str | None:
    """Supprime les espaces superflus; une chaîne vide devient ``None``."""
    if value is None:
        return None
    value = " ".join(value.split())
    return value or None


def _required(min_length: int):
    def validate(value: str) -> str:
        cleaned = clean_text(value)
        if cleaned is None or len(cleaned) < min_length:
            raise ValueError(f"Ce champ doit contenir au moins {min_length} caractère(s).")
        return cleaned

    return AfterValidator(validate)


def _code(value: str) -> str:
    """Code de référence : majuscules, espaces remplacés par « _ » (« sdia » → « SDIA »)."""
    return value.upper().replace(" ", "_")


RequiredText = Annotated[str, _required(1)]
"""Texte obligatoire, nettoyé (au moins 1 caractère utile)."""

NameText = Annotated[str, _required(2)]
"""Nom ou libellé nettoyé d’au moins 2 caractères utiles."""

OptionalText = Annotated[str | None, AfterValidator(clean_text)]
"""Texte facultatif nettoyé; une chaîne vide devient ``null``."""

CodeText = Annotated[str, _required(1), AfterValidator(_code)]
"""Code court en majuscules."""
