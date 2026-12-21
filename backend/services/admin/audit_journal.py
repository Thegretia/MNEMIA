"""Consultation du journal des actions sensibles (BF28), en lecture seule."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db.models.audit import AuditLog
from backend.db.models.identity import User
from backend.schemas.admin.journal import AuditLogRead


def search_audit_logs(
    session: Session,
    *,
    action: str | None = None,
    actor_id: UUID | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    outcome: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[AuditLogRead], int]:
    """Entrées les plus récentes d’abord. ``action`` se terminant par « . » filtre un préfixe."""
    statement = select(AuditLog)
    if action:
        if action.endswith("."):
            statement = statement.where(AuditLog.action.startswith(action, autoescape=True))
        else:
            statement = statement.where(AuditLog.action == action)
    if actor_id is not None:
        statement = statement.where(AuditLog.actor_id == actor_id)
    if target_type:
        statement = statement.where(AuditLog.target_type == target_type)
    if target_id:
        statement = statement.where(AuditLog.target_id == target_id)
    if outcome:
        statement = statement.where(AuditLog.outcome == outcome)
    if date_from is not None:
        statement = statement.where(AuditLog.created_at >= date_from)
    if date_to is not None:
        statement = statement.where(AuditLog.created_at <= date_to)

    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = session.execute(
        statement.add_columns(User.email, User.full_name)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        AuditLogRead(
            id=entry.id,
            created_at=entry.created_at,
            actor_id=entry.actor_id,
            actor_email=email,
            actor_name=full_name,
            action=entry.action,
            target_type=entry.target_type,
            target_id=entry.target_id,
            outcome=entry.outcome,
            details=entry.details or {},
            request_id=entry.request_id,
        )
        for entry, email, full_name in rows
    ]
    return items, total


def list_audit_actions(session: Session) -> list[str]:
    return list(
        session.scalars(select(AuditLog.action).distinct().order_by(AuditLog.action)).all()
    )
