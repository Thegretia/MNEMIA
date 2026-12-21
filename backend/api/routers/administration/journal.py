"""Consultation du journal des actions sensibles (BF28)."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from backend.api.routers.administration.common import AUTH_ERRORS, AdminUser, DbSession
from backend.schemas.admin.journal import AuditLogPage
from backend.services.admin import audit_journal


router = APIRouter(prefix="/admin", tags=["Administration"])


@router.get(
    "/audit-logs",
    response_model=AuditLogPage,
    summary="Consulter le journal des actions sensibles",
    description=(
        "Entrées les plus récentes d’abord. `action` accepte un nom exact "
        "(`account.deactivated`) ou un préfixe terminé par un point (`account.`)."
    ),
    responses=AUTH_ERRORS,
)
def list_audit_logs(
    _: AdminUser,
    session: DbSession,
    action: Annotated[str | None, Query(max_length=100)] = None,
    actor_id: Annotated[UUID | None, Query()] = None,
    target_type: Annotated[str | None, Query(max_length=100)] = None,
    target_id: Annotated[str | None, Query(max_length=100)] = None,
    outcome: Annotated[str | None, Query(max_length=40)] = None,
    date_from: Annotated[datetime | None, Query(description="ISO 8601, inclus.")] = None,
    date_to: Annotated[datetime | None, Query(description="ISO 8601, inclus.")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> AuditLogPage:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from doit précéder date_to.")
    items, total = audit_journal.search_audit_logs(
        session,
        action=action,
        actor_id=actor_id,
        target_type=target_type,
        target_id=target_id,
        outcome=outcome,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return AuditLogPage(items=items, total=total, page=page, page_size=page_size)


@router.get(
    "/audit-logs/actions",
    response_model=list[str],
    summary="Lister les types d’action présents dans le journal",
    responses=AUTH_ERRORS,
)
def list_audit_actions(_: AdminUser, session: DbSession) -> list[str]:
    return audit_journal.list_audit_actions(session)
