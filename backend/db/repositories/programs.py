"""Filières du catalogue."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db.models.catalog import Program


def get_program_by_code(session: Session, code: str) -> Program | None:
    """Filière portant ce code, sans tenir compte de la casse, ou ``None``."""
    return session.scalar(
        select(Program)
        .where(func.lower(Program.code) == code.strip().lower())
        .order_by(Program.code)
        .limit(1)
    )
