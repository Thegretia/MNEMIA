"""Listes de référence gérées par l’administrateur : années et enseignants.

Les filières sont déjà représentées par ``Program`` (``catalog.py``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from backend.db.models.catalog import Person
    from backend.db.models.identity import User


class AcademicYear(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Année proposée dans les filtres et formulaires ; ``year`` correspond à ``Memory.year``."""

    __tablename__ = "academic_years"
    __table_args__ = (
        CheckConstraint("year >= 1950 AND year <= 2100", name="academic_year_range"),
    )

    year: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    label: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Teacher(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Enseignant de référence : une personne (encadrant possible), liée ou non à un compte."""

    __tablename__ = "teachers"
    __table_args__ = (Index("ix_teachers_is_active", "is_active"),)

    person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )
    grade: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    person: Mapped[Person] = relationship(foreign_keys=[person_id])
    user: Mapped[User | None] = relationship(foreign_keys=[user_id])
