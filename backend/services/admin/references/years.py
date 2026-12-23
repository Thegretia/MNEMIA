"""Années (BF27); ``year`` correspond à ``Memory.year``."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models.catalog import Memory
from backend.db.models.identity import User
from backend.db.models.reference import AcademicYear
from backend.schemas.admin.references import AcademicYearCreate, AcademicYearUpdate
from backend.services.admin.common import AdminError, audit_and_commit, get_or_404
from backend.services.admin.references._shared import (
    ensure_unique,
    ensure_unused,
    list_entries,
    set_changes,
)


def list_years(session: Session, *, include_inactive: bool = False) -> list[AcademicYear]:
    return list_entries(
        session, AcademicYear, order_by=AcademicYear.year.desc(), include_inactive=include_inactive
    )


def get_year(session: Session, year_id: UUID) -> AcademicYear:
    return get_or_404(session, AcademicYear, year_id, "Année introuvable.")


def _ensure_label_free(session: Session, label: str | None, except_id: UUID | None = None) -> None:
    ensure_unique(
        session, AcademicYear.label, label, "Ce libellé est déjà utilisé.", except_id=except_id
    )


def create_year(session: Session, actor: User, payload: AcademicYearCreate) -> AcademicYear:
    label = payload.label or f"{payload.year - 1}-{payload.year}"
    if session.scalar(select(AcademicYear.id).where(AcademicYear.year == payload.year)):
        raise AdminError(409, "Cette année existe déjà.")
    _ensure_label_free(session, label)
    year = AcademicYear(year=payload.year, label=label, is_active=True)
    session.add(year)
    session.flush()
    audit_and_commit(
        session,
        actor,
        action="reference.year_created",
        target_type="academic_year",
        target_id=year.id,
        conflict_detail="Cette année existe déjà.",
        details={"year": year.year, "label": label},
    )
    return year


def update_year(
    session: Session, actor: User, year: AcademicYear, payload: AcademicYearUpdate
) -> AcademicYear:
    changes = set_changes(payload)
    _ensure_label_free(session, changes.get("label"), year.id)
    for key, value in changes.items():
        setattr(year, key, value)
    audit_and_commit(
        session,
        actor,
        action="reference.year_updated",
        target_type="academic_year",
        target_id=year.id,
        conflict_detail="Ce libellé est déjà utilisé.",
        details=changes,
    )
    return year


def delete_year(session: Session, actor: User, year: AcademicYear) -> None:
    ensure_unused(
        session, Memory.year == year.year, "Des mémoires portent cette année : désactive-la plutôt."
    )
    session.delete(year)
    audit_and_commit(
        session,
        actor,
        action="reference.year_deleted",
        target_type="academic_year",
        target_id=year.id,
        conflict_detail="L’année n’a pas pu être supprimée.",
        details={"year": year.year, "label": year.label},
    )
