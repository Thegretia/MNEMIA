from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.api.dependencies import CurrentUser, require_roles
from backend.db.models.identity import User
from backend.db.session import get_db
from backend.schemas.memory_access import AccessCheck, AccessUpdate, MemoryAccessRead
from backend.services import memory_access as service

router = APIRouter(tags=["Accès aux mémoires"])
StaffUser = Annotated[
    User, Depends(require_roles("admin_staff", "administrator", "super_admin"))
]
DbSession = Annotated[Session, Depends(get_db)]


@router.patch(
    "/staff/memories/{memory_id}/access",
    response_model=MemoryAccessRead,
    summary="Marquer un mémoire confidentiel ou sous embargo",
)
def update_access(
    memory_id: UUID, user: StaffUser, session: DbSession, payload: AccessUpdate
):
    return service.set_access(session, user, memory_id, payload)


@router.get(
    "/memories/{memory_id}/access-check",
    response_model=AccessCheck,
    summary="Vérifier si l'utilisateur connecté peut lire ce mémoire",
)
def access_check(memory_id: UUID, user: CurrentUser, session: DbSession):
    return service.read_access_check(session, user, memory_id)
