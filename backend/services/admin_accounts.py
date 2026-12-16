"""Administration des comptes (BF25) et attribution des rôles (BF26).

Les règles sont appliquées côté serveur :

* un administrateur ne peut pas accorder ni retirer un rôle de gestion qu’il ne possède pas
  lui-même (pas d’élévation de privilèges) ;
* seul un super administrateur agit sur le compte d’un autre super administrateur ;
* un administrateur ne peut ni se désactiver, ni se supprimer, ni se retirer ses propres
  droits de gestion ;
* il reste toujours au moins un super administrateur actif.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from backend.core.security import hash_password
from backend.db.models.audit import Notification
from backend.db.models.identity import Role, User, UserRole
from backend.db.models.ingestion import DocumentSource, ImportBatch, ProcessingJob
from backend.domain.enums import AccountStatus
from backend.domain.password_policy import ensure_strong_password
from backend.schemas.admin import AdminUserRead, RoleAssignmentRead, StaffAccountCreate
from backend.services.audit import record_audit
from backend.services.roles import effective_role_codes


MANAGEMENT_ROLES = frozenset({"admin_staff", "administrator", "super_admin"})
ADMIN_ROLES = frozenset({"administrator", "super_admin"})


class AdminError(Exception):
    """Refus métier traduit en réponse HTTP par le routeur."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


# --- Lecture --------------------------------------------------------------------------------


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
        pattern = f"%{query.strip().casefold()}%"
        statement = statement.where(
            or_(
                func.lower(User.full_name).like(pattern),
                func.lower(User.email).like(pattern),
                func.lower(func.coalesce(User.matricule, "")).like(pattern),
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


# --- Garde-fous ------------------------------------------------------------------------------


def _get_role(session: Session, code: str) -> Role:
    role = session.scalar(select(Role).where(Role.code == code))
    if role is None:
        raise AdminError(
            409, f"Le rôle « {code} » n’existe pas encore : lance le seeder des rôles."
        )
    return role


def _ensure_can_manage_target(actor: User, target: User) -> None:
    if "super_admin" in effective_role_codes(target) and "super_admin" not in effective_role_codes(
        actor
    ):
        raise AdminError(403, "Seul un super administrateur peut gérer ce compte.")


def _ensure_can_grant(actor: User, role_code: str) -> None:
    if role_code in MANAGEMENT_ROLES and role_code not in effective_role_codes(actor):
        raise AdminError(
            403, "Tu ne peux pas attribuer ni retirer un rôle de gestion que tu ne possèdes pas."
        )


def _active_super_admin_count(session: Session) -> int:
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


def _ensure_not_last_super_admin(session: Session, target: User) -> None:
    holds_directly = any(
        item.is_active and item.role.code == "super_admin" for item in target.role_assignments
    )
    if (
        holds_directly
        and target.account_status == AccountStatus.ACTIVE
        and _active_super_admin_count(session) <= 1
    ):
        raise AdminError(409, "Impossible : il doit rester au moins un super administrateur actif.")


def _commit(session: Session, conflict_detail: str) -> None:
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AdminError(409, conflict_detail) from exc


# --- BF25 : comptes du personnel --------------------------------------------------------------


def create_staff_account(session: Session, actor: User, payload: StaffAccountCreate) -> User:
    email = str(payload.email).strip().casefold()
    password = payload.password.get_secret_value()
    try:
        ensure_strong_password(password, email=email)
    except ValueError as exc:
        raise AdminError(422, str(exc)) from exc
    for code in payload.roles:
        _ensure_can_grant(actor, code)

    if session.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
        raise AdminError(409, "Un compte utilise déjà cette adresse électronique.")
    if payload.matricule and session.scalar(
        select(User.id).where(User.matricule == payload.matricule)
    ):
        raise AdminError(409, "Ce matricule est déjà utilisé.")

    roles = [_get_role(session, code) for code in payload.roles]
    now = datetime.now(UTC)
    user = User(
        full_name=payload.full_name,
        email=email,
        password_hash=hash_password(password),
        matricule=payload.matricule,
        grade=payload.grade,
        account_status=AccountStatus.ACTIVE,
        email_verified_at=now,
    )
    session.add(user)
    session.flush()
    for role in roles:
        session.add(
            UserRole(user_id=user.id, role_id=role.id, granted_by_id=actor.id, is_active=True)
        )
    record_audit(
        session,
        action="account.staff_created",
        actor_id=actor.id,
        target_type="user",
        target_id=user.id,
        details={"email": email, "roles": list(payload.roles)},
    )
    _commit(session, "Un compte utilise déjà cette adresse ou ce matricule.")
    session.expire(user)
    return get_user_or_404(session, user.id)


def validate_account(
    session: Session, actor: User, target: User, *, force: bool = False, reason: str | None = None
) -> User:
    if target.account_status == AccountStatus.ACTIVE:
        raise AdminError(409, "Ce compte est déjà actif.")
    if target.account_status == AccountStatus.DISABLED:
        raise AdminError(409, "Ce compte est désactivé : utilise la réactivation.")
    if target.email_verified_at is None and not force:
        raise AdminError(
            409,
            "L’adresse électronique n’est pas encore confirmée. "
            "Relance l’utilisateur ou valide avec force=true.",
        )
    target.account_status = AccountStatus.ACTIVE
    target.failed_login_attempts = 0
    target.locked_until = None
    record_audit(
        session,
        action="account.validated",
        actor_id=actor.id,
        target_type="user",
        target_id=target.id,
        details={"forced": force and target.email_verified_at is None, "reason": reason},
    )
    _commit(session, "Le compte n’a pas pu être validé.")
    return target


def deactivate_account(
    session: Session, actor: User, target: User, *, reason: str | None = None
) -> User:
    if target.id == actor.id:
        raise AdminError(409, "Tu ne peux pas désactiver ton propre compte.")
    _ensure_can_manage_target(actor, target)
    if target.account_status == AccountStatus.DISABLED:
        raise AdminError(409, "Ce compte est déjà désactivé.")
    _ensure_not_last_super_admin(session, target)
    target.account_status = AccountStatus.DISABLED
    target.token_version += 1  # révoque immédiatement les sessions ouvertes
    record_audit(
        session,
        action="account.deactivated",
        actor_id=actor.id,
        target_type="user",
        target_id=target.id,
        details={"reason": reason},
    )
    _commit(session, "Le compte n’a pas pu être désactivé.")
    return target


def reactivate_account(
    session: Session, actor: User, target: User, *, reason: str | None = None
) -> User:
    _ensure_can_manage_target(actor, target)
    if target.account_status != AccountStatus.DISABLED:
        raise AdminError(409, "Seul un compte désactivé peut être réactivé.")
    target.account_status = AccountStatus.ACTIVE
    target.failed_login_attempts = 0
    target.locked_until = None
    record_audit(
        session,
        action="account.reactivated",
        actor_id=actor.id,
        target_type="user",
        target_id=target.id,
        details={"reason": reason},
    )
    _commit(session, "Le compte n’a pas pu être réactivé.")
    return target


def unlock_account(session: Session, actor: User, target: User) -> User:
    _ensure_can_manage_target(actor, target)
    target.failed_login_attempts = 0
    target.locked_until = None
    record_audit(
        session,
        action="account.unlocked",
        actor_id=actor.id,
        target_type="user",
        target_id=target.id,
    )
    _commit(session, "Le compte n’a pas pu être débloqué.")
    return target


def delete_account(session: Session, actor: User, target: User) -> None:
    if target.id == actor.id:
        raise AdminError(409, "Tu ne peux pas supprimer ton propre compte.")
    _ensure_can_manage_target(actor, target)
    _ensure_not_last_super_admin(session, target)
    has_history = any(
        session.scalar(select(model.id).where(column == target.id).limit(1)) is not None
        for model, column in (
            (DocumentSource, DocumentSource.uploaded_by_id),
            (ImportBatch, ImportBatch.created_by_id),
            (ProcessingJob, ProcessingJob.requested_by_id),
        )
    )
    if has_history:
        raise AdminError(
            409,
            "Ce compte a importé des documents : désactive-le plutôt pour conserver la traçabilité.",
        )
    record_audit(
        session,
        action="account.deleted",
        actor_id=actor.id,
        target_type="user",
        target_id=target.id,
        details={"email": target.email, "full_name": target.full_name},
    )
    # Les notifications n’ont pas de sens sans leur destinataire.
    session.execute(delete(Notification).where(Notification.user_id == target.id))
    session.expire(target, ["notifications"])
    session.delete(target)
    _commit(session, "Le compte n’a pas pu être supprimé.")



# --- BF26 : rôles -------------------------------------------------------------------------------


def grant_role(session: Session, actor: User, target: User, role_code: str) -> User:
    _ensure_can_manage_target(actor, target)
    _ensure_can_grant(actor, role_code)
    role = _get_role(session, role_code)
    assignment = next((item for item in target.role_assignments if item.role_id == role.id), None)
    if assignment is not None and assignment.is_active:
        raise AdminError(409, "Ce rôle est déjà attribué à ce compte.")
    if assignment is None:
        assignment = UserRole(user_id=target.id, role_id=role.id, is_active=True)
        target.role_assignments.append(assignment)
    assignment.is_active = True
    assignment.granted_by_id = actor.id
    assignment.granted_at = datetime.now(UTC)
    record_audit(
        session,
        action="role.granted",
        actor_id=actor.id,
        target_type="user",
        target_id=target.id,
        details={"role": role_code},
    )
    _commit(session, "Le rôle n’a pas pu être attribué.")
    session.expire(target)
    return get_user_or_404(session, target.id)


def revoke_role(session: Session, actor: User, target: User, role_code: str) -> User:
    _ensure_can_manage_target(actor, target)
    _ensure_can_grant(actor, role_code)
    if target.id == actor.id and role_code in MANAGEMENT_ROLES:
        raise AdminError(409, "Tu ne peux pas retirer tes propres droits de gestion.")
    assignment = next(
        (
            item
            for item in target.role_assignments
            if item.role.code == role_code and item.is_active
        ),
        None,
    )
    if assignment is None:
        raise AdminError(404, "Ce rôle n’est pas attribué à ce compte.")
    if role_code == "super_admin":
        _ensure_not_last_super_admin(session, target)
    if sum(1 for item in target.role_assignments if item.is_active) <= 1:
        raise AdminError(
            409, "Un compte doit garder au moins un rôle : attribue d’abord le nouveau rôle."
        )
    # Le retrait est conservé (is_active = false) pour garder la trace de l’attribution.
    assignment.is_active = False
    assignment.granted_by_id = actor.id
    record_audit(
        session,
        action="role.revoked",
        actor_id=actor.id,
        target_type="user",
        target_id=target.id,
        details={"role": role_code},
    )
    _commit(session, "Le rôle n’a pas pu être retiré.")
    session.expire(target)
    return get_user_or_404(session, target.id)
