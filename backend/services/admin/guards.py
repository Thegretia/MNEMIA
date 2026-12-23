"""Garde-fous des actions d’administration sur les comptes et les rôles.

* un administrateur ne peut pas accorder ni retirer un rôle de gestion qu’il ne possède pas
  lui-même (pas d’élévation de privilèges) ;
* seul un super administrateur agit sur le compte d’un autre super administrateur ;
* il reste toujours au moins un super administrateur actif.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db.models.identity import Role, User, UserRole
from backend.domain.enums import AccountStatus
from backend.schemas.admin.accounts import MANAGEMENT_ROLE_CODES
from backend.services.admin.common import AdminError
from backend.services.roles import effective_role_codes


MANAGEMENT_ROLES = MANAGEMENT_ROLE_CODES


def active_assignment(user: User, role_code: str) -> UserRole | None:
    return next(
        (item for item in user.role_assignments if item.is_active and item.role.code == role_code),
        None,
    )


def get_role(session: Session, code: str) -> Role:
    role = session.scalar(select(Role).where(Role.code == code))
    if role is None:
        raise AdminError(
            409, f"Le rôle « {code} » n’existe pas encore : lance le seeder des rôles."
        )
    return role


def ensure_can_manage_target(actor: User, target: User) -> None:
    if "super_admin" in effective_role_codes(target) and "super_admin" not in effective_role_codes(
        actor
    ):
        raise AdminError(403, "Seul un super administrateur peut gérer ce compte.")


def ensure_can_grant(actor: User, role_code: str) -> None:
    if role_code in MANAGEMENT_ROLES and role_code not in effective_role_codes(actor):
        raise AdminError(
            403, "Tu ne peux pas attribuer ni retirer un rôle de gestion que tu ne possèdes pas."
        )


def _active_super_admin_count(session: Session) -> int:
    # Deux retraits simultanés ne doivent pas laisser zéro super administrateur : on verrouille les
    # affectations actives avant de les compter (FOR UPDATE, sans effet sous SQLite).
    session.execute(
        select(UserRole.user_id)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.code == "super_admin", UserRole.is_active.is_(True))
        .with_for_update(of=UserRole)
    ).all()
    return (
        session.scalar(
            select(func.count(func.distinct(UserRole.user_id)))
            .join(Role, Role.id == UserRole.role_id)
            .join(User, User.id == UserRole.user_id)
            .where(
                Role.code == "super_admin",
                UserRole.is_active.is_(True),
                User.account_status == AccountStatus.ACTIVE,
            )
        )
        or 0
    )


def ensure_not_last_super_admin(session: Session, target: User) -> None:
    if (
        active_assignment(target, "super_admin") is not None
        and target.account_status == AccountStatus.ACTIVE
        and _active_super_admin_count(session) <= 1
    ):
        raise AdminError(409, "Impossible : il doit rester au moins un super administrateur actif.")
