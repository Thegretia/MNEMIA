"""Personnes citées par les mémoires (auteurs et encadrants), distinctes des comptes."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models.catalog import Person
from backend.domain.names import normalize_person_name


@dataclass(frozen=True)
class ParticipantInput:
    """Nom à enregistrer et, pour un import, le texte exact lu sur la page de garde."""

    full_name: str
    source_text: str | None = None


def get_or_create_person(session: Session, full_name: str) -> Person:
    """Réutilise la personne de même nom normalisé, sinon la crée.

    Deux homonymes parfaits partagent donc la même entrée : le nom est la seule information lue.
    """
    normalized = normalize_person_name(full_name)
    if not normalized:
        raise ValueError("Un nom de personne doit contenir au moins une lettre ou un chiffre.")
    person = session.scalar(
        select(Person)
        .where(Person.normalized_name == normalized)
        .order_by(Person.created_at, Person.id)
        .limit(1)
    )
    if person is None:
        person = Person(full_name=" ".join(full_name.split()), normalized_name=normalized)
        session.add(person)
        session.flush()
    return person
