from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from backend.db.models._types import enum_type
from backend.domain.enums import AccountStatus

if TYPE_CHECKING:
    from backend.db.models.assistant import ChatSession
    from backend.db.models.audit import AuditLog, Notification
    from backend.db.models.ingestion import DocumentSource, ImportBatch, ProcessingJob


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_email", "email"),
        Index("uq_users_email_ci", text("lower(email)"), unique=True),
        Index("ix_users_account_status", "account_status"),
    )

    full_name: Mapped[str] = mapped_column(String(180), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    matricule: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=True)
    grade: Mapped[str | None] = mapped_column(String(120), nullable=True)
    account_status: Mapped[AccountStatus] = mapped_column(
        enum_type(AccountStatus, "account_status"),
        nullable=False,
        default=AccountStatus.PENDING,
    )
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    failed_login_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    role_assignments: Mapped[list[UserRole]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        foreign_keys="UserRole.user_id",
    )
    granted_role_assignments: Mapped[list[UserRole]] = relationship(
        back_populates="granted_by",
        foreign_keys="UserRole.granted_by_id",
    )
    uploaded_documents: Mapped[list[DocumentSource]] = relationship(
        back_populates="uploaded_by", foreign_keys="DocumentSource.uploaded_by_id"
    )
    import_batches: Mapped[list[ImportBatch]] = relationship(
        back_populates="created_by", foreign_keys="ImportBatch.created_by_id"
    )
    requested_jobs: Mapped[list[ProcessingJob]] = relationship(
        back_populates="requested_by", foreign_keys="ProcessingJob.requested_by_id"
    )
    chat_sessions: Mapped[list[ChatSession]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    audit_entries: Mapped[list[AuditLog]] = relationship(
        back_populates="actor", foreign_keys="AuditLog.actor_id"
    )
    notifications: Mapped[list[Notification]] = relationship(back_populates="user")


class Role(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "roles"

    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    parent_role_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("roles.id", ondelete="RESTRICT"), nullable=True
    )
    is_system_role: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    parent_role: Mapped[Role | None] = relationship(
        remote_side="Role.id", back_populates="child_roles"
    )
    child_roles: Mapped[list[Role]] = relationship(back_populates="parent_role")
    user_assignments: Mapped[list[UserRole]] = relationship(
        back_populates="role", cascade="all, delete-orphan"
    )


class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = (Index("ix_user_roles_role_active", "role_id", "is_active"),)

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("roles.id", ondelete="RESTRICT"), primary_key=True
    )
    granted_by_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    user: Mapped[User] = relationship(
        back_populates="role_assignments", foreign_keys=[user_id]
    )
    role: Mapped[Role] = relationship(back_populates="user_assignments")
    granted_by: Mapped[User | None] = relationship(
        back_populates="granted_role_assignments", foreign_keys=[granted_by_id]
    )
