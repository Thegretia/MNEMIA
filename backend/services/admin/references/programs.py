"""Filières (BF27)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from backend.db.models.catalog import Memory, Program
from backend.db.models.identity import User
from backend.schemas.admin.references import ProgramCreate, ProgramUpdate
from backend.services.admin.common import audit_and_commit, get_or_404
from backend.services.admin.references._shared import (
    ensure_unique,
    ensure_unused,
    list_entries,
    set_changes,
)


def list_programs(session: Session, *, include_inactive: bool = False) -> list[Program]:
    return list_entries(session, Program, order_by=Program.name, include_inactive=include_inactive)


def get_program(session: Session, program_id: UUID) -> Program:
    return get_or_404(session, Program, program_id, "Filière introuvable.")


def _ensure_program_unique(
    session: Session, code: str | None, name: str | None, except_id: UUID | None = None
) -> None:
    ensure_unique(session, Program.code, code, "Une filière utilise déjà ce code.", except_id=except_id)
    ensure_unique(session, Program.name, name, "Une filière utilise déjà ce nom.", except_id=except_id)


def create_program(session: Session, actor: User, payload: ProgramCreate) -> Program:
    _ensure_program_unique(session, payload.code, payload.name)
    program = Program(code=payload.code, name=payload.name, is_active=True)
    session.add(program)
    session.flush()
    audit_and_commit(
        session,
        actor,
        action="reference.program_created",
        target_type="program",
        target_id=program.id,
        conflict_detail="Cette filière existe déjà.",
        details={"code": program.code, "name": program.name},
    )
    return program


def update_program(
    session: Session, actor: User, program: Program, payload: ProgramUpdate
) -> Program:
    changes = set_changes(payload)
    _ensure_program_unique(session, changes.get("code"), changes.get("name"), program.id)
    for key, value in changes.items():
        setattr(program, key, value)
    audit_and_commit(
        session,
        actor,
        action="reference.program_updated",
        target_type="program",
        target_id=program.id,
        conflict_detail="Cette filière existe déjà.",
        details=changes,
    )
    return program


def delete_program(session: Session, actor: User, program: Program) -> None:
    ensure_unused(
        session,
        Memory.program_id == program.id,
        "Des mémoires utilisent cette filière : désactive-la plutôt.",
    )
    session.delete(program)
    audit_and_commit(
        session,
        actor,
        action="reference.program_deleted",
        target_type="program",
        target_id=program.id,
        conflict_detail="La filière n’a pas pu être supprimée.",
        details={"code": program.code, "name": program.name},
    )
