"""Cas d’usage des comptes : inscription, confirmation, mot de passe et profil.

Exigences couvertes : BF01 (inscription), BF02 (confirmation d’adresse, le compte reste
en attente de validation), BF03 (mot de passe oublié), BF05 (profil et mot de passe).
La validation du compte (pending → active) appartient à l’administration des comptes.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.core.config import Settings
from backend.core.security import (
    EMAIL_CONFIRMATION_PURPOSE,
    PASSWORD_RESET_PURPOSE,
    create_action_token,
    decode_action_token,
    hash_password,
    state_fingerprint,
    verify_password,
)
from backend.db.models.identity import Role, User, UserRole
from backend.domain.enums import AccountStatus
from backend.domain.password_policy import ensure_strong_password
from backend.schemas.account import (
    PasswordChangeRequest,
    ProfileUpdate,
    RegistrationRequest,
)
from backend.services.audit import record_audit
from backend.services.email import (
    OutgoingEmail,
    email_confirmation_message,
    password_changed_message,
    password_reset_message,
)
from backend.services.roles import effective_role_codes


class AccountError(Exception):
    """Erreur métier traduite en réponse HTTP par la couche API."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


INVALID_LINK = "Lien invalide ou expiré. Demande un nouveau lien."
EMAIL_TAKEN = "Un compte existe déjà avec cette adresse électronique."
MATRICULE_TAKEN = "Ce matricule est déjà associé à un compte."


def normalize_matricule(matricule: str | None) -> str | None:
    return matricule.upper() if matricule else None


def find_user_by_email(session: Session, email: str) -> User | None:
    return session.scalar(select(User).where(func.lower(User.email) == email.strip().casefold()))


def _matricule_taken(session: Session, matricule: str, *, except_user: User | None = None) -> bool:
    query = select(User.id).where(User.matricule == matricule)
    if except_user is not None:
        query = query.where(User.id != except_user.id)
    return session.scalar(query) is not None


def _commit_or_conflict(session: Session) -> None:
    """Deux inscriptions simultanées peuvent passer les vérifications : la base tranche."""
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        message = str(exc.orig).casefold()
        detail = MATRICULE_TAKEN if "matricule" in message else EMAIL_TAKEN
        raise AccountError(409, detail) from exc


# --- Jetons ---------------------------------------------------------------------------


def _confirmation_fingerprint(user: User) -> str:
    return state_fingerprint(EMAIL_CONFIRMATION_PURPOSE, str(user.id), user.email.casefold())


def _reset_fingerprint(user: User) -> str:
    # Le hachage change à chaque nouveau mot de passe (sel aléatoire) : le lien sert une fois.
    return state_fingerprint(PASSWORD_RESET_PURPOSE, str(user.id), user.email, user.password_hash)


def build_confirmation_email(user: User, settings: Settings) -> OutgoingEmail:
    token = create_action_token(
        user_id=user.id,
        purpose=EMAIL_CONFIRMATION_PURPOSE,
        fingerprint=_confirmation_fingerprint(user),
        lifetime=timedelta(hours=settings.email_confirmation_token_hours),
        settings=settings,
    )
    link = settings.frontend_url(settings.frontend_confirm_email_path, token=token)
    return email_confirmation_message(
        to=user.email,
        full_name=user.full_name,
        link=link,
        hours=settings.email_confirmation_token_hours,
    )


def build_reset_email(user: User, settings: Settings) -> OutgoingEmail:
    token = create_action_token(
        user_id=user.id,
        purpose=PASSWORD_RESET_PURPOSE,
        fingerprint=_reset_fingerprint(user),
        lifetime=timedelta(minutes=settings.password_reset_token_minutes),
        settings=settings,
    )
    link = settings.frontend_url(settings.frontend_reset_password_path, token=token)
    return password_reset_message(
        to=user.email,
        full_name=user.full_name,
        link=link,
        minutes=settings.password_reset_token_minutes,
    )


def _user_from_token(
    session: Session, token: str, *, purpose: str, settings: Settings
) -> tuple[User, str]:
    try:
        user_id, fingerprint = decode_action_token(token, purpose=purpose, settings=settings)
    except jwt.InvalidTokenError as exc:
        raise AccountError(400, INVALID_LINK) from exc
    user = session.get(User, user_id)
    if user is None or user.account_status == AccountStatus.DISABLED:
        raise AccountError(400, INVALID_LINK)
    return user, fingerprint


# --- BF01 : inscription ------------------------------------------------------------------


def register_user(session: Session, payload: RegistrationRequest) -> User:
    if find_user_by_email(session, payload.email) is not None:
        raise AccountError(409, EMAIL_TAKEN)
    matricule = normalize_matricule(payload.matricule)
    if matricule and _matricule_taken(session, matricule):
        raise AccountError(409, MATRICULE_TAKEN)

    role = session.scalar(select(Role).where(Role.code == payload.profile_type))
    if role is None:
        raise AccountError(
            503, "Les rôles de référence ne sont pas initialisés (lancer le seeder)."
        )

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password.get_secret_value()),
        matricule=matricule,
        grade=payload.grade,
        account_status=AccountStatus.PENDING,
        email_verified_at=None,
        failed_login_attempts=0,
        token_version=0,
    )
    session.add(user)
    session.flush()
    session.add(UserRole(user_id=user.id, role_id=role.id, is_active=True))
    record_audit(
        session,
        action="account.register",
        actor_id=user.id,
        target_type="user",
        target_id=user.id,
        details={"profile_type": payload.profile_type},
    )
    _commit_or_conflict(session)
    return user


# --- BF02 : confirmation de l’adresse -----------------------------------------------------


def confirm_email(session: Session, token: str, settings: Settings) -> User:
    user, fingerprint = _user_from_token(
        session, token, purpose=EMAIL_CONFIRMATION_PURPOSE, settings=settings
    )
    if fingerprint != _confirmation_fingerprint(user):
        raise AccountError(400, INVALID_LINK)
    if user.email_verified_at is None:
        user.email_verified_at = datetime.now(UTC)
        record_audit(
            session,
            action="account.email_confirmed",
            actor_id=user.id,
            target_type="user",
            target_id=user.id,
        )
        session.commit()
    return user


def confirmation_email_to_resend(session: Session, email: str, settings: Settings) -> OutgoingEmail | None:
    """Rien n’est envoyé si l’adresse est inconnue ou déjà confirmée (réponse identique)."""
    user = find_user_by_email(session, email)
    if user is None or user.email_verified_at is not None or user.account_status != AccountStatus.PENDING:
        return None
    return build_confirmation_email(user, settings)


# --- BF03 : mot de passe oublié -----------------------------------------------------------


def reset_email_for(session: Session, email: str, settings: Settings) -> OutgoingEmail | None:
    """Rien n’est envoyé pour une adresse inconnue ou un compte désactivé (réponse identique)."""
    user = find_user_by_email(session, email)
    if user is None or user.account_status == AccountStatus.DISABLED:
        return None
    record_audit(
        session,
        action="account.password_reset_requested",
        actor_id=user.id,
        target_type="user",
        target_id=user.id,
    )
    session.commit()
    return build_reset_email(user, settings)


def _set_new_password(user: User, new_password: str) -> None:
    user.password_hash = hash_password(new_password)
    user.token_version += 1  # ferme toutes les sessions ouvertes
    user.failed_login_attempts = 0
    user.locked_until = None


def _ensure_password_not_derived_from_email(password: str, email: str) -> None:
    """Le schéma ne connaît pas l'adresse du compte : la règle « pas d'e-mail dans le mot de passe » s'applique ici."""
    try:
        ensure_strong_password(password, email=email)
    except ValueError as exc:
        raise AccountError(422, str(exc)) from exc


def reset_password(session: Session, token: str, new_password: str, settings: Settings) -> User:
    user, fingerprint = _user_from_token(
        session, token, purpose=PASSWORD_RESET_PURPOSE, settings=settings
    )
    if fingerprint != _reset_fingerprint(user):
        raise AccountError(400, INVALID_LINK)
    _ensure_password_not_derived_from_email(new_password, user.email)
    if verify_password(new_password, user.password_hash):
        raise AccountError(422, "Le nouveau mot de passe doit être différent de l’actuel.")
    _set_new_password(user, new_password)
    # Ouvrir le lien reçu par e-mail prouve aussi la possession de l’adresse.
    if user.email_verified_at is None:
        user.email_verified_at = datetime.now(UTC)
    record_audit(
        session,
        action="account.password_reset",
        actor_id=user.id,
        target_type="user",
        target_id=user.id,
    )
    session.commit()
    return user


# --- BF05 : profil et changement de mot de passe ------------------------------------------


def update_profile(session: Session, user: User, payload: ProfileUpdate) -> User:
    changes = payload.model_dump(exclude_unset=True)
    roles = effective_role_codes(user)

    if "matricule" in changes:
        changes["matricule"] = normalize_matricule(changes["matricule"])
        if changes["matricule"] is None and "student" in roles:
            raise AccountError(422, "Le matricule est obligatoire pour un étudiant.")
        if changes["matricule"] and _matricule_taken(
            session, changes["matricule"], except_user=user
        ):
            raise AccountError(409, MATRICULE_TAKEN)
    if "grade" in changes and changes["grade"] is None and "teacher" in roles:
        raise AccountError(422, "Le grade est obligatoire pour un enseignant.")

    modified = sorted(field for field, value in changes.items() if getattr(user, field) != value)
    for field in modified:
        setattr(user, field, changes[field])
    if modified:
        record_audit(
            session,
            action="account.profile_updated",
            actor_id=user.id,
            target_type="user",
            target_id=user.id,
            details={"fields": modified},
        )
        _commit_or_conflict(session)
    return user


def change_password(session: Session, user: User, payload: PasswordChangeRequest) -> OutgoingEmail:
    if not verify_password(payload.current_password.get_secret_value(), user.password_hash):
        record_audit(
            session,
            action="account.password_change",
            outcome="failure",
            actor_id=user.id,
            target_type="user",
            target_id=user.id,
            details={"reason": "wrong_current_password"},
        )
        session.commit()
        raise AccountError(400, "Le mot de passe actuel est incorrect.")
    _ensure_password_not_derived_from_email(payload.new_password.get_secret_value(), user.email)
    _set_new_password(user, payload.new_password.get_secret_value())
    record_audit(
        session,
        action="account.password_change",
        actor_id=user.id,
        target_type="user",
        target_id=user.id,
    )
    session.commit()
    return password_changed_message(to=user.email, full_name=user.full_name)


def password_changed_notice(user: User) -> OutgoingEmail:
    return password_changed_message(to=user.email, full_name=user.full_name)
