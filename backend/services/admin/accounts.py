"""Administration des comptes (BF25) : lecture, création du personnel, validation,
désactivation, réactivation, déblocage et suppression.

Les garde-fous communs aux comptes et aux rôles sont dans ``guards.py``; un administrateur ne
peut ni se désactiver ni se supprimer lui-même.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.core.security import hash_password
from backend.db.models.audit import Notification
from backend.db.models.identity import User, UserRole
from backend.db.models.ingestion import DocumentSource, ImportBatch, ProcessingJob
from backend.domain.enums import AccountStatus
from backend.domain.password_policy import ensure_strong_password
from backend.schemas.admin.accounts import StaffAccountCreate
from backend.services.admin.account_queries import get_user_or_404
from backend.services.admin.common import AdminError, audit_and_commit
from backend.services.accounts import normalize_matricule
from backend.services.admin.guards import (
    ensure_can_grant,
    ensure_can_manage_target,
    ensure_not_last_super_admin,
    get_role,
)
from backend.services.notifications import add_notification


# --- Outils communs aux actions sur un compte ------------------------------------------------


def audit_user_action(
    session: Session,
    actor: User,
    target: User,
    action: str,
    conflict_detail: str,
    **details,
) -> None:
    audit_and_commit(
        session,
        actor,
        action=action,
        target_type="user",
        target_id=target.id,
        conflict_detail=conflict_detail,
        details=details,
    )


def clear_login_lock(user: User) -> None:
    user.failed_login_attempts = 0
    user.locked_until = None


def reload_user(session: Session, user: User) -> User:
    """Relit le compte et ses rôles après validation, pour une réponse à jour."""
    session.expire(user)
    return get_user_or_404(session, user.id)


# --- BF25 : comptes du personnel --------------------------------------------------------------


def create_staff_account(session: Session, actor: User, payload: StaffAccountCreate) -> User:
    email = str(payload.email).strip().casefold()
    password = payload.password.get_secret_value()
    try:
        ensure_strong_password(password, email=email)
    except ValueError as exc:
        raise AdminError(422, str(exc)) from exc
    for code in payload.roles:
        ensure_can_grant(actor, code)

    if session.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
        raise AdminError(409, "Un compte utilise déjà cette adresse électronique.")
    matricule = normalize_matricule(payload.matricule)
    if matricule and session.scalar(select(User.id).where(User.matricule == matricule)):
        raise AdminError(409, "Ce matricule est déjà utilisé.")

    roles = [get_role(session, code) for code in payload.roles]
    user = User(
        full_name=payload.full_name,
        email=email,
        password_hash=hash_password(password),
        matricule=matricule,
        grade=payload.grade,
        account_status=AccountStatus.ACTIVE,
        email_verified_at=datetime.now(UTC),
    )
    session.add(user)
    session.flush()
    for role in roles:
        session.add(
            UserRole(user_id=user.id, role_id=role.id, granted_by_id=actor.id, is_active=True)
        )
    audit_user_action(
        session,
        actor,
        user,
        "account.staff_created",
        "Un compte utilise déjà cette adresse ou ce matricule.",
        email=email,
        roles=list(payload.roles),
    )
    return reload_user(session, user)


def validate_account(
    session: Session, actor: User, target: User, *, force: bool = False, reason: str | None = None
) -> User:
    if target.account_status == AccountStatus.ACTIVE:
        raise AdminError(409, "Ce compte est déjà actif.")
    if target.account_status == AccountStatus.DISABLED:
        raise AdminError(409, "Ce compte est désactivé : utilise la réactivation.")
    if target.account_status != AccountStatus.PENDING:
        raise AdminError(409, "Seul un compte en attente peut être validé.")
    unverified = target.email_verified_at is None
    if unverified and not force:
        raise AdminError(
            409,
            "L’adresse électronique n’est pas encore confirmée. "
            "Relance l’utilisateur ou valide avec force=true.",
        )
    target.account_status = AccountStatus.ACTIVE
    clear_login_lock(target)
    add_notification(
        session,
        user_id=target.id,
        kind="account_validated",
        message="Ton compte MNEMIA a été validé. Tu peux maintenant te connecter.",
        payload={"account_status": AccountStatus.ACTIVE.value},
    )
    audit_user_action(
        session,
        actor,
        target,
        "account.validated",
        "Le compte n’a pas pu être validé.",
        forced=unverified,
        reason=reason,
    )
    return target


def reject_account(
    session: Session, actor: User, target: User, *, reason: str | None = None
) -> User:
    """Reject a pending registration using the existing disabled account state."""
    if target.account_status != AccountStatus.PENDING:
        raise AdminError(409, "Seul un compte en attente peut être refusé.")
    clean_reason = reason.strip() if reason else None
    target.account_status = AccountStatus.DISABLED
    target.token_version += 1
    message = "Ta demande de compte MNEMIA a été refusée."
    if clean_reason:
        message += f" Motif : {clean_reason}"
    add_notification(
        session,
        user_id=target.id,
        kind="account_rejected",
        message=message,
        payload={
            "account_status": AccountStatus.DISABLED.value,
            "reason": clean_reason,
        },
    )
    audit_user_action(
        session,
        actor,
        target,
        "account.rejected",
        "Le compte n’a pas pu être refusé.",
        reason=clean_reason,
    )
    return target


def deactivate_account(
    session: Session, actor: User, target: User, *, reason: str | None = None
) -> User:
    if target.id == actor.id:
        raise AdminError(409, "Tu ne peux pas désactiver ton propre compte.")
    ensure_can_manage_target(actor, target)
    if target.account_status == AccountStatus.DISABLED:
        raise AdminError(409, "Ce compte est déjà désactivé.")
    ensure_not_last_super_admin(session, target)
    target.account_status = AccountStatus.DISABLED
    target.token_version += 1  # révoque immédiatement les sessions ouvertes
    audit_user_action(
        session,
        actor,
        target,
        "account.deactivated",
        "Le compte n’a pas pu être désactivé.",
        reason=reason,
    )
    return target


def reactivate_account(
    session: Session, actor: User, target: User, *, force: bool = False, reason: str | None = None
) -> User:
    ensure_can_manage_target(actor, target)
    if target.account_status != AccountStatus.DISABLED:
        raise AdminError(409, "Seul un compte désactivé peut être réactivé.")
    if target.email_verified_at is None and not force:
        raise AdminError(
            409,
            "L’adresse électronique n’a jamais été confirmée. "
            "Réactive avec force=true si tu en es sûr.",
        )
    target.account_status = AccountStatus.ACTIVE
    clear_login_lock(target)
    audit_user_action(
        session,
        actor,
        target,
        "account.reactivated",
        "Le compte n’a pas pu être réactivé.",
        reason=reason,
    )
    return target


def unlock_account(session: Session, actor: User, target: User) -> User:
    ensure_can_manage_target(actor, target)
    clear_login_lock(target)
    audit_user_action(
        session, actor, target, "account.unlocked", "Le compte n’a pas pu être débloqué."
    )
    return target


def _has_import_history(session: Session, user: User) -> bool:
    return any(
        session.scalar(select(column).where(column == user.id).limit(1)) is not None
        for column in (
            DocumentSource.uploaded_by_id,
            ImportBatch.created_by_id,
            ProcessingJob.requested_by_id,
        )
    )


def delete_account(session: Session, actor: User, target: User) -> None:
    if target.id == actor.id:
        raise AdminError(409, "Tu ne peux pas supprimer ton propre compte.")
    ensure_can_manage_target(actor, target)
    ensure_not_last_super_admin(session, target)
    if _has_import_history(session, target):
        raise AdminError(
            409,
            "Ce compte a importé des documents : désactive-le plutôt pour conserver la traçabilité.",
        )
    # Les notifications n’ont pas de sens sans leur destinataire.
    session.execute(delete(Notification).where(Notification.user_id == target.id))
    session.expire(target, ["notifications"])
    session.delete(target)
    audit_user_action(
        session,
        actor,
        target,
        "account.deleted",
        "Le compte n’a pas pu être supprimé.",
        email=target.email,
        full_name=target.full_name,
    )
