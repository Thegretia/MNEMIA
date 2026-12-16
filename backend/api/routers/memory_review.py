from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.api.dependencies import require_roles
from backend.db.models.identity import User
from backend.db.session import get_db
from backend.domain.enums import ReviewStatus
from backend.schemas.memory_review import (
    MemoryCreate,
    MemoryReviewRead,
    MemoryUpdate,
    ReviewDecision,
)
from backend.services import memory_review as service

router = APIRouter(prefix="/staff/memories", tags=["Fiches (personnel)"])
StaffUser = Annotated[
    User,
    Depends(require_roles("administrative_staff", "administrator", "super_admin")),
]
DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[MemoryReviewRead], summary="Lister les fiches")
def list_memories(
    _: StaffUser,
    session: DbSession,
    review_status: ReviewStatus | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    return service.list_memories(session, review_status, limit, offset)


@router.post(
    "",
    response_model=MemoryReviewRead,
    status_code=status.HTTP_201_CREATED,
    summary="Saisir une fiche manuellement",
)
def create_memory(user: StaffUser, session: DbSession, payload: MemoryCreate):
    return service.create_memory(session, user, payload)


@router.get("/{memory_id}", response_model=MemoryReviewRead, summary="Voir une fiche")
def read_memory(memory_id: UUID, _: StaffUser, session: DbSession):
    return service.to_read(service.load_memory(session, memory_id))


@router.patch("/{memory_id}", response_model=MemoryReviewRead, summary="Corriger une fiche")
def update_memory(
    memory_id: UUID, user: StaffUser, session: DbSession, payload: MemoryUpdate
):
    return service.update_memory(session, user, memory_id, payload)


@router.post(
    "/{memory_id}/review",
    response_model=MemoryReviewRead,
    summary="Vérifier une fiche (approuver, corriger, rejeter)",
)
def review_memory(
    memory_id: UUID, user: StaffUser, session: DbSession, payload: ReviewDecision
):
    return service.review_memory(session, user, memory_id, payload)
