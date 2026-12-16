"""Écriture dans le journal des actions sensibles (table audit_logs)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from backend.db.models.audit import AuditLog


def record_audit(
    session: Session,
    *,
    action: str,
    outcome: str = "success",
    actor_id: UUID | None = None,
    target_type: str | None = None,
    target_id: UUID | str | None = None,
    details: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> AuditLog:
    """Ajoute une entrée à la session courante; la transaction de l’appelant la valide.

    Ne jamais placer de mot de passe, de jeton ou de secret dans ``details``.
    """
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        outcome=outcome,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        details=details or {},
        request_id=request_id,
    )
    session.add(entry)
    return entry
