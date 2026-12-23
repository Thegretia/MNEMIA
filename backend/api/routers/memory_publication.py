from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.api.dependencies import require_roles
from backend.db.models.identity import User
from backend.db.session import get_db
from backend.schemas.memory_publication import (
    DuplicateCandidate,
    MemoryStatusRead,
    PublishRequest,
)
from backend.services import memory_publication as service

router = APIRouter(prefix="/staff/memories", tags=["Publication (personnel)"])
StaffUser = Annotated[
    User, Depends(require_roles("admin_staff", "administrator", "super_admin"))
]
AdminUser = Annotated[User, Depends(require_roles("administrator", "super_admin"))]
DbSession = Annotated[Session, Depends(get_db)]


@router.get(
    "/{memory_id}/duplicates",
    response_model=list[DuplicateCandidate],
    summary="Signaler les doublons probables",
)
def list_duplicates(memory_id: UUID, _: StaffUser, session: DbSession):
    return service.list_duplicates(session, memory_id)


@router.post(
    "/{memory_id}/publish",
    response_model=MemoryStatusRead,
    summary="Publier une fiche approuvée",
)
def publish(
    memory_id: UUID,
    user: StaffUser,
    session: DbSession,
    payload: PublishRequest | None = None,
):
    confirm = payload.confirm_duplicate if payload else False
    return service.publish_memory(session, user, memory_id, confirm)


@router.post(
    "/{memory_id}/unpublish",
    response_model=MemoryStatusRead,
    summary="Dépublier une fiche",
)
def unpublish(memory_id: UUID, user: StaffUser, session: DbSession):
    return service.unpublish_memory(session, user, memory_id)


@router.post(
    "/{memory_id}/archive",
    response_model=MemoryStatusRead,
    summary="Archiver une fiche (réversible)",
)
def archive(memory_id: UUID, user: StaffUser, session: DbSession):
    return service.archive_memory(session, user, memory_id)


@router.post(
    "/{memory_id}/restore",
    response_model=MemoryStatusRead,
    summary="Restaurer une fiche archivée (administrateur)",
)
def restore(memory_id: UUID, user: AdminUser, session: DbSession):
    return service.restore_memory(session, user, memory_id)
