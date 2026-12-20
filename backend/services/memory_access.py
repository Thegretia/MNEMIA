from datetime import date
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import and_, or_, select, true
from sqlalchemy.orm import Session

from backend.db.models.audit import AuditLog
from backend.db.models.catalog import Memory
from backend.db.models.identity import User
from backend.domain.enums import AccessLevel, PublicationStatus
from backend.schemas.memory_access import AccessCheck, AccessUpdate, MemoryAccessRead
from backend.services.roles import effective_role_codes
from backend.services.search.visibility import local_today

STAFF_ROLES = {"admin_staff", "administrator", "super_admin"}


def is_staff(user: User) -> bool:
    return bool(STAFF_ROLES & set(effective_role_codes(user)))


def embargo_is_over(memory: Memory, today: date | None = None) -> bool:
    today = today or local_today()
    return memory.embargo_until is not None and memory.embargo_until < today


def check_access(user: User, memory: Memory, today: date | None = None) -> AccessCheck:
    """Règle unique d'accès : à réutiliser pour la lecture du PDF et le chatbot."""
    if is_staff(user):
        return AccessCheck(allowed=True, reason="Accès réservé au personnel.")
    if memory.publication_status != PublicationStatus.PUBLISHED:
        return AccessCheck(allowed=False, reason="Fiche non publiée.")
    if memory.access_level == AccessLevel.NORMAL:
        return AccessCheck(allowed=True, reason="Mémoire en accès normal.")
    if memory.access_level == AccessLevel.EMBARGOED:
        if embargo_is_over(memory, today):
            return AccessCheck(allowed=True, reason="Embargo terminé.")
        return AccessCheck(
            allowed=False,
            reason=f"Mémoire sous embargo jusqu'au {memory.embargo_until}.",
        )
    return AccessCheck(allowed=False, reason="Mémoire confidentiel.")


def ensure_access(user: User, memory: Memory) -> None:
    result = check_access(user, memory)
    if result.allowed:
        return
    if memory.publication_status != PublicationStatus.PUBLISHED:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Fiche introuvable.")
    raise HTTPException(status.HTTP_403_FORBIDDEN, detail=result.reason)


def visible_filter(user: User, today: date | None = None):
    """Condition SQL à ajouter aux requêtes de recherche et de liste."""
    if is_staff(user):
        return true()
    today = today or local_today()
    return and_(
        Memory.publication_status == PublicationStatus.PUBLISHED,
        or_(
            Memory.access_level == AccessLevel.NORMAL,
            and_(
                Memory.access_level == AccessLevel.EMBARGOED,
                Memory.embargo_until < today,
            ),
        ),
    )


def get_memory(session: Session, memory_id: UUID, lock: bool = False) -> Memory:
    query = (
        select(Memory)
        .where(Memory.id == memory_id)
        .execution_options(populate_existing=True)
    )
    if lock:
        query = query.with_for_update()
    memory = session.scalar(query)
    if memory is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Fiche introuvable.")
    return memory


def read_access_check(session: Session, user: User, memory_id: UUID) -> AccessCheck:
    memory = get_memory(session, memory_id)
    result = check_access(user, memory)
    if not result.allowed and memory.publication_status != PublicationStatus.PUBLISHED:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Fiche introuvable.")
    return result


def set_access(
    session: Session, user: User, memory_id: UUID, payload: AccessUpdate
) -> MemoryAccessRead:
    memory = get_memory(session, memory_id, lock=True)
    before = {
        "access_level": memory.access_level.value,
        "embargo_until": memory.embargo_until.isoformat()
        if memory.embargo_until
        else None,
    }
    memory.access_level = payload.access_level
    memory.embargo_until = payload.embargo_until
    after = {
        "access_level": payload.access_level.value,
        "embargo_until": payload.embargo_until.isoformat()
        if payload.embargo_until
        else None,
    }
    session.add(
        AuditLog(
            actor_id=user.id,
            action="memory.access_update",
            target_type="memory",
            target_id=str(memory.id),
            outcome="success",
            details={"before": before, "after": after},
        )
    )
    session.commit()
    session.refresh(memory)
    return MemoryAccessRead.model_validate(memory)
