"""Lecture des comptes pour l’administration : liste filtrée, détail et sérialisation."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from backend.db.models.identity import Role, User, UserRole
from backend.domain.enums import AccountStatus
from backend.schemas.admin.accounts import AdminUserRead, RoleAssignmentRead
from backend.services.admin.common import AdminError
from backend.services.roles import effective_role_codes


def _with_roles():
    return (
        selectinload(User.role_assignments)
        .selectinload(UserRole.role)
        .selectinload(Role.parent_role)
        .selectinload(Role.parent_role)
    )


def serialize_admin_user(user: User) -> AdminUserRead:
    now = datetime.now(UTC)
    locked_until = user.locked_until
    if locked_until is not None and locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=UTC)
    assignments = sorted(user.role_assignments, key=lambda item: item.role.code)
    return AdminUserRead(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        matricule=user.matricule,
        grade=user.grade,
        account_status=user.account_status.value,
        email_verified=user.email_verified_at is not None,
        is_locked=locked_until is not None and locked_until > now,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        roles=sorted(item.role.code for item in assignments if item.is_active),
        effective_roles=sorted(effective_role_codes(user)),
        role_assignments=[
            RoleAssignmentRead(
                code=item.role.code,
                name=item.role.name,
                is_active=item.is_active,
                granted_at=item.granted_at,
                granted_by_id=item.granted_by_id,
            )
            for item in assignments
        ],
    )


def list_users(
    session: Session,
    *,
    status: AccountStatus | None = None,
    role_code: str | None = None,
    query: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[User], int]:
    statement = select(User)
    if status is not None:
        statement = statement.where(User.account_status == status)
    if role_code:
        statement = statement.where(
            User.id.in_(
                select(UserRole.user_id)
                .join(Role, Role.id == UserRole.role_id)
                .where(Role.code == role_code, UserRole.is_active.is_(True))
            )
        )
    if query:
        term = query.strip().casefold()  # « % » et « _ » sont cherchés tels quels
        statement = statement.where(
            or_(
                func.lower(User.full_name).contains(term, autoescape=True),
                func.lower(User.email).contains(term, autoescape=True),
                func.lower(func.coalesce(User.matricule, "")).contains(term, autoescape=True),
            )
        )
    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    users = session.scalars(
        statement.options(_with_roles())
        .order_by(User.created_at.desc(), User.email)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(users), total


def get_user_or_404(session: Session, user_id: UUID) -> User:
    user = session.scalar(select(User).where(User.id == user_id).options(_with_roles()))
    if user is None:
        raise AdminError(404, "Compte introuvable.")
    return user
