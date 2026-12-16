"""Outils partagés par les services d’administration : erreurs métier, lecture et validation."""

from __future__ import annotations

from enum import Enum
from typing import Any, TypeVar
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.db.models.identity import User
from backend.services.audit import record_audit


ModelT = TypeVar("ModelT")


class AdminError(Exception):
    """Refus métier, traduit en réponse HTTP par les routeurs."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def get_or_404(session: Session, model: type[ModelT], object_id: UUID, detail: str) -> ModelT:
    instance = session.get(model, object_id)
    if instance is None:
        raise AdminError(404, detail)
    return instance


def jsonable(details: dict[str, Any]) -> dict[str, Any]:
    """Rend les détails du journal sérialisables en JSON (UUID et énumérations en texte)."""
    return {
        key: str(value) if isinstance(value, UUID) else value.value if isinstance(value, Enum) else value
        for key, value in details.items()
    }


def audit_and_commit(
    session: Session,
    actor: User,
    *,
    action: str,
    target_type: str,
    target_id: UUID,
    conflict_detail: str,
    details: dict[str, Any] | None = None,
) -> None:
    """Journalise l’action puis valide la transaction; un doublon en base devient un 409."""
    record_audit(
        session,
        action=action,
        actor_id=actor.id,
        target_type=target_type,
        target_id=target_id,
        details=jsonable(details or {}),
    )
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AdminError(409, conflict_detail) from exc
