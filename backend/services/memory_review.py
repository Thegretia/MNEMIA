from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.db import repositories as catalog
from backend.db.models.audit import AuditLog
from backend.db.models.catalog import Memory, Program
from backend.db.models.identity import User
from backend.domain.enums import ParticipantType, PublicationStatus, ReviewStatus
from backend.schemas.memory_review import (
    MemoryCreate,
    MemoryReviewRead,
    MemoryUpdate,
    ReviewDecision,
)


def load_memory(session: Session, memory_id: UUID, *, lock: bool = False) -> Memory:
    memory = catalog.get_memory(session, memory_id, lock=lock)
    if memory is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Fiche introuvable.")
    return memory


def to_read(memory: Memory) -> MemoryReviewRead:
    return MemoryReviewRead(
        id=memory.id,
        theme=memory.theme,
        abstract=memory.abstract,
        year=memory.year,
        program_code=memory.program.code if memory.program else None,
        authors=catalog.participant_names(memory, ParticipantType.AUTHOR),
        supervisors=catalog.participant_names(memory, ParticipantType.SUPERVISOR),
        publication_status=memory.publication_status,
        review_status=memory.review_status,
        access_level=memory.access_level,
        embargo_until=memory.embargo_until,
        reviewed_by_id=memory.reviewed_by_id,
        missing_fields=catalog.missing_fields(memory),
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
    program = catalog.get_program_by_code(session, code)
    if program is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Filière inconnue."
        )
    return program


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
    memories = catalog.list_memories(
        session, review_status=review_status, limit=limit, offset=offset
    )
    return [to_read(memory) for memory in memories]


def create_memory(session: Session, user: User, payload: MemoryCreate) -> MemoryReviewRead:
    memory = catalog.create_memory(
        session,
        theme=payload.theme,
        abstract=payload.abstract,
        year=payload.year,
        program=_resolve_program(session, payload.program_code),
        authors=payload.authors,
        supervisors=payload.supervisors,
    )
    _log(session, user, "memory.create", memory, {"source": "manual"})
    session.commit()
    return to_read(load_memory(session, memory.id))


def update_memory(
    session: Session, user: User, memory_id: UUID, payload: MemoryUpdate
) -> MemoryReviewRead:
    memory = load_memory(session, memory_id, lock=True)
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
    fields = {key: changes[key] for key in ("theme", "abstract", "year") if key in changes}
    if "program_code" in changes:
        fields["program"] = _resolve_program(session, changes["program_code"])
    catalog.update_memory(
        session,
        memory,
        fields,
        authors=changes.get("authors"),
        supervisors=changes.get("supervisors"),
    )
    _log(session, user, "memory.update", memory, {"fields": sorted(changes)})
    session.commit()
    return to_read(load_memory(session, memory_id))


def review_memory(
    session: Session, user: User, memory_id: UUID, decision: ReviewDecision
) -> MemoryReviewRead:
    memory = load_memory(session, memory_id, lock=True)
    _ensure_editable(memory)
    if decision.status == ReviewStatus.APPROVED and memory.theme is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Le thème est requis pour approuver la fiche.",
        )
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
