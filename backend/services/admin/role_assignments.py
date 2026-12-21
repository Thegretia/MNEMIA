"""Attribution et retrait des rôles (BF26).

Un compte peut cumuler plusieurs rôles; le retrait désactive l’attribution au lieu de
l’effacer, pour garder l’historique. Un compte garde au moins un rôle.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from backend.db.models.identity import User, UserRole
from backend.services.admin.accounts import audit_user_action, reload_user
from backend.services.admin.common import AdminError
from backend.services.admin.guards import (
    MANAGEMENT_ROLES,
    active_assignment,
    ensure_can_grant,
    ensure_can_manage_target,
    ensure_not_last_super_admin,
    get_role,
)


def grant_role(session: Session, actor: User, target: User, role_code: str) -> User:
    ensure_can_manage_target(actor, target)
    ensure_can_grant(actor, role_code)
    role = get_role(session, role_code)
    assignment = next((item for item in target.role_assignments if item.role_id == role.id), None)
    if assignment is not None and assignment.is_active:
        raise AdminError(409, "Ce rôle est déjà attribué à ce compte.")
    if assignment is None:
        # Sinon, une ancienne attribution retirée est simplement réactivée.
        assignment = UserRole(user_id=target.id, role_id=role.id)
        target.role_assignments.append(assignment)
    assignment.is_active = True
    assignment.granted_by_id = actor.id
    assignment.granted_at = datetime.now(UTC)
    audit_user_action(
        session, actor, target, "role.granted", "Le rôle n’a pas pu être attribué.", role=role_code
    )
    return reload_user(session, target)


def revoke_role(session: Session, actor: User, target: User, role_code: str) -> User:
    ensure_can_manage_target(actor, target)
    ensure_can_grant(actor, role_code)
    if target.id == actor.id and role_code in MANAGEMENT_ROLES:
        raise AdminError(409, "Tu ne peux pas retirer tes propres droits de gestion.")
    assignment = active_assignment(target, role_code)
    if assignment is None:
        raise AdminError(404, "Ce rôle n’est pas attribué à ce compte.")
    if role_code == "super_admin":
        ensure_not_last_super_admin(session, target)
    if sum(1 for item in target.role_assignments if item.is_active) <= 1:
        raise AdminError(
            409, "Un compte doit garder au moins un rôle : attribue d’abord le nouveau rôle."
        )
    # Le retrait est conservé (is_active = false) pour garder la trace de l’attribution.
    assignment.is_active = False
    assignment.granted_by_id = actor.id
    audit_user_action(
        session, actor, target, "role.revoked", "Le rôle n’a pas pu être retiré.", role=role_code
    )
    return reload_user(session, target)
