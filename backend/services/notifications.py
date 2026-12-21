"""Helpers for durable, user-scoped in-app notifications."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from backend.db.models.audit import Notification


def add_notification(
    session: Session,
    *,
    user_id: UUID,
    kind: str,
    message: str,
    payload: dict[str, Any] | None = None,
) -> Notification:
    notification = Notification(
        user_id=user_id,
        kind=kind,
        message=message,
        payload=payload or {},
    )
    session.add(notification)
    return notification
