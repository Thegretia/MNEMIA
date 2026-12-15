import logging
import secrets
from datetime import timedelta

import jwt
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..deps import current_user
from ..errors import ApiError
from ..mailer import send_mail
from ..models import LoginAttempt, User
from ..schemas import ConfirmOut, LoginIn, RegisterIn, TokenOut, UserOut
from ..security import (
    create_access_token,
    create_confirm_token,
    decode_token,
    hash_password,
    utcnow,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])
log = logging.getLogger("mnemia.auth")


def _send_confirmation(user: User) -> None:
    token = create_confirm_token(user.id, user.confirm_nonce or "")
    link = f"{settings.frontend_url.rstrip('/')}/confirmation?token={token}"
    send_mail(
        user.email,
        "MNEMIA : confirmez votre adresse électronique",
        f"Bonjour {user.full_name},\n\nPour confirmer votre adresse, ouvrez ce lien "
        f"(valable {settings.confirm_token_hours} h) :\n{link}\n\n"
        "Votre compte sera ensuite validé par l'administration.\n"
        "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.",
    )


@router.post("/register", status_code=202)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    """Réponse identique que l'adresse existe ou non (pas d'énumération de comptes)."""
    existing = db.scalar(select(User).where(User.email == data.email))
    if existing:
        send_mail(
            data.email,
            "MNEMIA : vous avez déjà un compte",
            f"Bonjour,\n\nUne inscription vient d'être demandée avec cette adresse, mais un compte "
            f"existe déjà. Connectez-vous ici : {settings.frontend_url.rstrip('/')}/connexion\n"
            "Mot de passe oublié ? Utilisez le lien « Mot de passe oublié » de la page de connexion.",
        )
    else:
        user = User(
            full_name=data.full_name,
            email=data.email,
            profile=data.profile,
            identifier=data.identifier,
            password_hash=hash_password(data.password),
            roles=[data.profile],
            status="pending",
            confirm_nonce=secrets.token_urlsafe(16),
        )
        db.add(user)
        db.commit()
        _send_confirmation(user)
    return {"email": data.email, "message": "Un lien de confirmation vient d'être envoyé."}


@router.post("/confirm-email", response_model=ConfirmOut)
def confirm_email(payload: dict, db: Session = Depends(get_db)):
    """Idempotent : rouvrir le lien affiche le même résultat."""
    token = str(payload.get("token", ""))
    try:
        data = decode_token(token, "confirm")
    except jwt.ExpiredSignatureError:
        raise ApiError(410, "token_expired", "Ce lien a expiré. Demandez un nouveau lien de confirmation.")
    except jwt.InvalidTokenError:
        raise ApiError(400, "token_invalid", "Ce lien de confirmation n'est pas valide.")
    user = db.get(User, int(data["sub"]))
    if not user or user.confirm_nonce != data.get("nonce"):
        raise ApiError(400, "token_invalid", "Ce lien de confirmation n'est pas valide.")
    if not user.email_confirmed:
        user.email_confirmed_at = utcnow()
        db.commit()
    return ConfirmOut(email=user.email, profile=user.profile, status=user.status)


@router.post("/resend-confirmation", status_code=202)
def resend_confirmation(payload: dict, db: Session = Depends(get_db)):
    email = str(payload.get("email", "")).strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user and not user.email_confirmed and user.status == "pending":
        _send_confirmation(user)
    return {"message": "Si un compte en attente existe pour cette adresse, un lien vient d'être envoyé."}


def _attempt(db: Session, email: str) -> LoginAttempt:
    att = db.get(LoginAttempt, email)
    if not att:
        att = LoginAttempt(email=email, failures=0)
        db.add(att)
    return att


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    now = utcnow()
    att = _attempt(db, data.email)

    if att.locked_until and att.locked_until > now:
        raise ApiError(
            423,
            "account_locked",
            "Compte temporairement bloqué après trop de tentatives échouées.",
            retry_after_seconds=int((att.locked_until - now).total_seconds()),
            lock_minutes=settings.lock_minutes,
            max_attempts=settings.max_failed_logins,
        )
    if att.locked_until and att.locked_until <= now:
        att.failures, att.locked_until = 0, None  # le blocage est terminé

    user = db.scalar(select(User).where(User.email == data.email))
    ok = verify_password(data.password, user.password_hash if user else None)

    if not ok:
        att.failures += 1
        att.updated_at = now
        if att.failures >= settings.max_failed_logins:
            att.locked_until = now + timedelta(minutes=settings.lock_minutes)
            att.failures = 0
            db.commit()
            log.warning("Blocage temporaire du compte %s", data.email)
            raise ApiError(
                423,
                "account_locked",
                "Compte temporairement bloqué après trop de tentatives échouées.",
                retry_after_seconds=settings.lock_minutes * 60,
                lock_minutes=settings.lock_minutes,
                max_attempts=settings.max_failed_logins,
            )
        remaining = settings.max_failed_logins - att.failures
        db.commit()
        raise ApiError(
            401,
            "invalid_credentials",
            "Adresse ou mot de passe incorrect.",
            remaining_attempts=remaining,
        )

    # Mot de passe correct
    att.failures, att.locked_until = 0, None
    db.commit()
    assert user is not None
    if not user.email_confirmed:
        raise ApiError(
            403, "email_not_confirmed",
            "Votre adresse électronique n'est pas encore confirmée. Ouvrez le lien reçu par e-mail.",
            email=user.email,
        )
    if user.status == "pending":
        raise ApiError(
            403, "account_pending", "Votre compte n'est pas encore validé.",
            email=user.email, profile=user.profile,
        )
    if user.status != "active":
        raise ApiError(403, "account_disabled", "Ce compte est désactivé. Contactez l'administration.")
    return TokenOut(access_token=create_access_token(user.id, user.roles or []), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user
