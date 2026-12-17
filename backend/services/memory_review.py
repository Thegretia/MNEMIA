import unicodedata
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.db.models.audit import AuditLog
from backend.db.models.catalog import Memory, MemoryParticipant, Person, Program
from backend.db.models.identity import User
from backend.domain.enums import ParticipantType, PublicationStatus, ReviewStatus
from backend.schemas.memory_review import (
    MemoryCreate,
    MemoryReviewRead,
    MemoryUpdate,
    ReviewDecision,
)


def normalize_name(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(plain.casefold().split())


def _loading_options():
    return (
        selectinload(Memory.program),
        selectinload(Memory.participants).selectinload(MemoryParticipant.person),
    )


def load_memory(session: Session, memory_id: UUID) -> Memory:
    memory = session.scalar(
        select(Memory)
        .where(Memory.id == memory_id)
        .options(*_loading_options())
        .execution_options(populate_existing=True)
    )
    if memory is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Fiche introuvable.")
    return memory


def to_read(memory: Memory) -> MemoryReviewRead:
    def names(kind: ParticipantType) -> list[str]:
        return [
            link.person.full_name
            for link in memory.participants
            if link.participant_type == kind
        ]

    return MemoryReviewRead(
        id=memory.id,
        theme=memory.theme,
        abstract=memory.abstract,
        year=memory.year,
        program_code=memory.program.code if memory.program else None,
        authors=names(ParticipantType.AUTHOR),
        supervisors=names(ParticipantType.SUPERVISOR),
        publication_status=memory.publication_status,
        review_status=memory.review_status,
        access_level=memory.access_level,
        embargo_until=memory.embargo_until,
        reviewed_by_id=memory.reviewed_by_id,
    )


def _ensure_editable(memory: Memory) -> None:
    if memory.publication_status in (
        PublicationStatus.PUBLISHED,
        PublicationStatus.ARCHIVED,
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Dépubliez la fiche avant de la modifier.",
        )


def _resolve_program(session: Session, code: str | None) -> Program | None:
    if code is None:
        return None
    program = session.scalar(select(Program).where(Program.code == code))
    if program is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Filière inconnue."
        )
    return program


def _set_participants(
    session: Session, memory: Memory, kind: ParticipantType, names: list[str]
) -> None:
    for link in [x for x in memory.participants if x.participant_type == kind]:
        memory.participants.remove(link)
    session.flush()
    seen: set[str] = set()
    position = 0
    for full_name in names:
        key = normalize_name(full_name)
        if not key or key in seen:
            continue
        seen.add(key)
        person = session.scalar(
            select(Person).where(Person.normalized_name == key).limit(1)
        )
        if person is None:
            person = Person(full_name=full_name, normalized_name=key)
            session.add(person)
        memory.participants.append(
            MemoryParticipant(person=person, participant_type=kind, position=position)
        )
        position += 1
    session.flush()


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


def list_memories(
    session: Session, review_status: ReviewStatus | None, limit: int, offset: int
) -> list[MemoryReviewRead]:
    query = select(Memory).options(*_loading_options())
    if review_status is not None:
        query = query.where(Memory.review_status == review_status)
    query = query.order_by(Memory.created_at.desc()).limit(limit).offset(offset)
    return [to_read(m) for m in session.scalars(query).all()]


def create_memory(session: Session, user: User, payload: MemoryCreate) -> MemoryReviewRead:
    memory = Memory(
        theme=payload.theme,
        abstract=payload.abstract or None,
        year=payload.year,
        program=_resolve_program(session, payload.program_code),
    )
    session.add(memory)
    session.flush()
    _set_participants(session, memory, ParticipantType.AUTHOR, payload.authors)
    _set_participants(session, memory, ParticipantType.SUPERVISOR, payload.supervisors)
    _log(session, user, "memory.create", memory, {"source": "manual"})
    session.commit()
    return to_read(load_memory(session, memory.id))


def update_memory(
    session: Session, user: User, memory_id: UUID, payload: MemoryUpdate
) -> MemoryReviewRead:
    memory = load_memory(session, memory_id)
    _ensure_editable(memory)
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Aucune modification."
        )
    for required in ("theme", "authors", "supervisors"):
        if required in changes and changes[required] is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Le champ {required} ne peut pas être nul.",
            )
    if "theme" in changes:
        memory.theme = changes["theme"]
    if "abstract" in changes:
        memory.abstract = changes["abstract"] or None
    if "year" in changes:
        memory.year = changes["year"]
    if "program_code" in changes:
        memory.program = _resolve_program(session, changes["program_code"])
    if "authors" in changes:
        _set_participants(session, memory, ParticipantType.AUTHOR, changes["authors"])
    if "supervisors" in changes:
        _set_participants(
            session, memory, ParticipantType.SUPERVISOR, changes["supervisors"]
        )
    memory.review_status = ReviewStatus.NOT_REVIEWED
    memory.reviewed_by_id = None
    _log(session, user, "memory.update", memory, {"fields": sorted(changes)})
    session.commit()
    return to_read(load_memory(session, memory_id))


def review_memory(
    session: Session, user: User, memory_id: UUID, decision: ReviewDecision
) -> MemoryReviewRead:
    memory = load_memory(session, memory_id)
    _ensure_editable(memory)
    if decision.status == ReviewStatus.APPROVED and not any(
        x.participant_type == ParticipantType.AUTHOR for x in memory.participants
    ):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Au moins un auteur est requis pour approuver la fiche.",
        )
    memory.review_status = decision.status
    memory.reviewed_by_id = user.id
    _log(
        session,
        user,
        "memory.review",
        memory,
        {"decision": decision.status.value, "comment": decision.comment},
    )
    session.commit()
    return to_read(load_memory(session, memory_id))
