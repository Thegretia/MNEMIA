import unicodedata
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.db.models.audit import AuditLog
from backend.db.models.catalog import Memory
from backend.db.models.identity import User
from backend.domain.enums import ParticipantType, PublicationStatus, ReviewStatus
from backend.schemas.memory_publication import DuplicateCandidate, MemoryStatusRead


def normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(plain.casefold().split())


def get_memory(session: Session, memory_id: UUID, lock: bool = False) -> Memory:
    query = (
        select(Memory)
        .where(Memory.id == memory_id)
        .options(selectinload(Memory.participants))
        .execution_options(populate_existing=True)
    )
    if lock:
        query = query.with_for_update()
    memory = session.scalar(query)
    if memory is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Fiche introuvable.")
    return memory


def _author_ids(memory: Memory) -> set[UUID]:
    return {
        link.person_id
        for link in memory.participants
        if link.participant_type == ParticipantType.AUTHOR
    }


def find_duplicates(session: Session, memory: Memory) -> list[DuplicateCandidate]:
    # Deux thèmes manquants ne font pas un doublon.
    theme_key = normalize_text(memory.theme or "")
    authors = _author_ids(memory)
    others = session.scalars(
        select(Memory)
        .where(
            Memory.id != memory.id,
            Memory.publication_status != PublicationStatus.ARCHIVED,
        )
        .options(selectinload(Memory.participants))
    ).all()
    found: list[DuplicateCandidate] = []
    for other in others:
        if theme_key and normalize_text(other.theme or "") == theme_key:
            reason = "Même thème"
        elif (
            memory.year is not None
            and other.year == memory.year
            and authors & _author_ids(other)
        ):
            reason = "Même année et au moins un auteur en commun"
        else:
            continue
        found.append(
            DuplicateCandidate(
                id=other.id,
                theme=other.theme,
                year=other.year,
                publication_status=other.publication_status,
                reason=reason,
            )
        )
    return found


def _log(session: Session, user: User, action: str, memory: Memory, details: dict) -> None:
    session.add(
        AuditLog(
            actor_id=user.id,
            action=action,
            target_type="memory",
            target_id=str(memory.id),
            outcome="success",
            details=details,
        )
    )


def _conflict(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail=message)


def _finish(session: Session, memory: Memory) -> MemoryStatusRead:
    session.commit()
    session.refresh(memory)
    return MemoryStatusRead.model_validate(memory)


def list_duplicates(session: Session, memory_id: UUID) -> list[DuplicateCandidate]:
    return find_duplicates(session, get_memory(session, memory_id))


def publish_memory(
    session: Session, user: User, memory_id: UUID, confirm_duplicate: bool
) -> MemoryStatusRead:
    memory = get_memory(session, memory_id, lock=True)
    if memory.publication_status == PublicationStatus.PUBLISHED:
        raise _conflict("La fiche est déjà publiée.")
    if memory.publication_status == PublicationStatus.ARCHIVED:
        raise _conflict("Restaurez la fiche avant de la publier.")
    if memory.review_status != ReviewStatus.APPROVED:
        raise _conflict("La fiche doit être vérifiée et approuvée avant publication.")
    duplicates = find_duplicates(session, memory)
    if duplicates and not confirm_duplicate:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail={
                "message": "Doublon probable : confirmez pour publier quand même.",
                "duplicates": [
                    {"id": str(d.id), "theme": d.theme, "reason": d.reason}
                    for d in duplicates
                ],
            },
        )
    memory.publication_status = PublicationStatus.PUBLISHED
    _log(
        session,
        user,
        "memory.publish",
        memory,
        {"duplicates_confirmed": [str(d.id) for d in duplicates]},
    )
    return _finish(session, memory)


def unpublish_memory(session: Session, user: User, memory_id: UUID) -> MemoryStatusRead:
    memory = get_memory(session, memory_id, lock=True)
    if memory.publication_status != PublicationStatus.PUBLISHED:
        raise _conflict("Seule une fiche publiée peut être dépubliée.")
    memory.publication_status = PublicationStatus.UNPUBLISHED
    _log(session, user, "memory.unpublish", memory, {})
    return _finish(session, memory)


def archive_memory(session: Session, user: User, memory_id: UUID) -> MemoryStatusRead:
    memory = get_memory(session, memory_id, lock=True)
    if memory.publication_status == PublicationStatus.ARCHIVED:
        raise _conflict("La fiche est déjà archivée.")
    previous = memory.publication_status
    memory.publication_status = PublicationStatus.ARCHIVED
    _log(session, user, "memory.archive", memory, {"previous": previous.value})
    return _finish(session, memory)


def restore_memory(session: Session, user: User, memory_id: UUID) -> MemoryStatusRead:
    memory = get_memory(session, memory_id, lock=True)
    if memory.publication_status != PublicationStatus.ARCHIVED:
        raise _conflict("Seule une fiche archivée peut être restaurée.")
    memory.publication_status = PublicationStatus.UNPUBLISHED
    _log(session, user, "memory.restore", memory, {})
    return _finish(session, memory)
