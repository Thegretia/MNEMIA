"""Outils communs aux listes de référence : changements, unicité, utilisation."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db.models.catalog import Memory
from backend.services.admin.common import AdminError


def set_changes(payload) -> dict[str, Any]:
    """Champs envoyés et non nuls : ``null`` ne vaut jamais effacement pour ces champs."""
    return {key: value for key, value in payload.model_dump(exclude_unset=True).items() if value is not None}


def ensure_unused(session: Session, condition, detail: str) -> None:
    if session.scalar(select(Memory.id).where(condition).limit(1)) is not None:
        raise AdminError(409, detail)


def ensure_unique(
    session: Session, column, value: str | None, detail: str, *, except_id: UUID | None = None
) -> None:
    """Refuse une valeur déjà prise, sans tenir compte de la casse."""
    if value is None:
        return
    statement = select(column.class_.id).where(func.lower(column) == value.casefold())
    if except_id is not None:
        statement = statement.where(column.class_.id != except_id)
    if session.scalar(statement) is not None:
        raise AdminError(409, detail)


def list_entries(session: Session, model, *, order_by, include_inactive: bool) -> list:
    statement = select(model).order_by(order_by)
    if not include_inactive:
        statement = statement.where(model.is_active.is_(True))
    return list(session.scalars(statement).all())
