"""Persistance des fiches de mémoire.

Un champ non trouvé reste ``None`` (RG06) et une fiche naît toujours « à vérifier » (RG02) :
publier ou approuver passe par les services de vérification et de publication.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.db.models.catalog import Memory, MemoryParticipant, Program
from backend.db.repositories.people import ParticipantInput, get_or_create_person
from backend.domain.enums import ParticipantType, PublicationStatus, ReviewStatus
from backend.domain.names import normalize_person_name

EDITABLE_FIELDS = frozenset({"theme", "abstract", "year", "program"})


def _loading_options():
    return (
        selectinload(Memory.program),
        selectinload(Memory.participants).selectinload(MemoryParticipant.person),
    )


def _clean(value: Any) -> Any:
    """Un texte vide ou blanc est un champ manquant, pas une valeur."""
    return (value.strip() or None) if isinstance(value, str) else value


def get_memory(session: Session, memory_id: UUID, *, lock: bool = False) -> Memory | None:
    """Fiche avec sa filière et ses participants, relue en base, ou ``None``.

    ``lock=True`` pose un verrou de ligne (FOR UPDATE, limité à la fiche) jusqu'au prochain commit :
    à utiliser avant de modifier la fiche, pour que deux requêtes simultanées s'enchaînent.
    """
    query = (
        select(Memory)
        .where(Memory.id == memory_id)
        .options(*_loading_options())
        .execution_options(populate_existing=True)
    )
    if lock:
        query = query.with_for_update(of=Memory)
    return session.scalar(query)


def list_memories(
    session: Session,
    *,
    review_status: ReviewStatus | None = None,
    publication_status: PublicationStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Memory]:
    """Fiches les plus récentes d'abord. Aucun droit appliqué : réservé aux usages du personnel."""
    query = select(Memory).options(*_loading_options())
    if review_status is not None:
        query = query.where(Memory.review_status == review_status)
    if publication_status is not None:
        query = query.where(Memory.publication_status == publication_status)
    query = query.order_by(Memory.created_at.desc(), Memory.id).limit(limit).offset(offset)
    return list(session.scalars(query).all())


def create_memory(
    session: Session,
    *,
    theme: str | None = None,
    abstract: str | None = None,
    year: int | None = None,
    program: Program | None = None,
    authors: Iterable[str | ParticipantInput] = (),
    supervisors: Iterable[str | ParticipantInput] = (),
) -> Memory:
    """Crée une fiche « à vérifier », même incomplète."""
    memory = Memory(
        theme=_clean(theme),
        abstract=_clean(abstract),
        year=year,
        program=program,
        publication_status=PublicationStatus.NEEDS_REVIEW,
        review_status=ReviewStatus.NOT_REVIEWED,
    )
    session.add(memory)
    session.flush()
    set_participants(session, memory, ParticipantType.AUTHOR, authors)
    set_participants(session, memory, ParticipantType.SUPERVISOR, supervisors)
    return memory


def update_memory(
    session: Session,
    memory: Memory,
    changes: dict[str, Any],
    *,
    authors: Iterable[str | ParticipantInput] | None = None,
    supervisors: Iterable[str | ParticipantInput] | None = None,
) -> None:
    """Applique les champs fournis et annule la vérification précédente.

    Les champs absents de ``changes`` ne bougent pas; ``None`` pour une liste de participants
    signifie « inchangée », une liste vide l'efface. Le statut de publication est conservé.
    Une fiche publiée est refusée : sa vérification ne peut être annulée sans dépublication.
    """
    unknown = set(changes) - EDITABLE_FIELDS
    if unknown:
        raise ValueError(f"Champs non modifiables : {', '.join(sorted(unknown))}.")
    if memory.publication_status == PublicationStatus.PUBLISHED:
        raise ValueError("Une fiche publiée doit être dépubliée avant modification.")
    for field, value in changes.items():
        setattr(memory, field, _clean(value))
    if authors is not None:
        set_participants(session, memory, ParticipantType.AUTHOR, authors)
    if supervisors is not None:
        set_participants(session, memory, ParticipantType.SUPERVISOR, supervisors)
    memory.review_status = ReviewStatus.NOT_REVIEWED
    memory.reviewed_by_id = None
    session.flush()


def set_participants(
    session: Session,
    memory: Memory,
    kind: ParticipantType,
    participants: Iterable[str | ParticipantInput],
) -> None:
    """Remplace les auteurs ou les encadrants, dans l'ordre donné (RG05).

    Les noms vides et les répétitions sont ignorés. Le texte lu à l'import est conservé pour
    une personne déjà présente si le nouvel appel n'en fournit pas.
    """
    previous = [link for link in memory.participants if link.participant_type == kind]
    source_texts = {link.person_id: link.source_text for link in previous}
    for link in previous:
        memory.participants.remove(link)
    # Les anciennes lignes doivent disparaître avant de réutiliser leurs positions.
    session.flush()

    seen: set[UUID] = set()
    for item in participants:
        entry = ParticipantInput(item) if isinstance(item, str) else item
        if not normalize_person_name(entry.full_name):
            continue
        person = get_or_create_person(session, entry.full_name)
        if person.id in seen:
            continue
        memory.participants.append(
            MemoryParticipant(
                person=person,
                participant_type=kind,
                position=len(seen),
                source_text=entry.source_text or source_texts.get(person.id),
            )
        )
        seen.add(person.id)
    session.flush()


def participant_names(memory: Memory, kind: ParticipantType) -> list[str]:
    links = [link for link in memory.participants if link.participant_type == kind]
    return [link.person.full_name for link in sorted(links, key=lambda link: link.position)]


def missing_fields(memory: Memory) -> list[str]:
    """Champs à compléter par le personnel, dans l'ordre de la fiche."""
    values = {
        "theme": memory.theme,
        "authors": participant_names(memory, ParticipantType.AUTHOR),
        "supervisors": participant_names(memory, ParticipantType.SUPERVISOR),
        "year": memory.year,
        "program_code": memory.program,
        "abstract": memory.abstract,
    }
    return [name for name, value in values.items() if value is None or value == []]
