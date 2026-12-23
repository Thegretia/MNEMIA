from datetime import UTC, datetime, timedelta
from hmac import compare_digest
from secrets import token_urlsafe
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.api.dependencies import CurrentUser
from backend.core.config import Settings, get_settings
from backend.core.security import (
    create_access_token,
    decode_access_token,
    verify_password,
    verify_password_dummy,
)
from backend.db.models.identity import User, UserRole
from backend.db.session import get_db
from backend.domain.enums import AccountStatus
from backend.schemas.auth import CsrfTokenRead, LoginRequest, UserRead
from backend.services.roles import effective_role_codes
from backend.services.rate_limit import enforce_rate_limit


router = APIRouter(prefix="/auth", tags=["Authentification"])
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


def serialize_user(user: User) -> UserRead:
    return UserRead(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        account_status=user.account_status.value,
        roles=sorted(effective_role_codes(user)),
    )


def set_session_cookies(
    response: Response, *, access_token: str, csrf_token: str, settings: Settings
) -> None:
    max_age = settings.jwt_access_minutes * 60
    cookie_options = {
        "max_age": max_age,
        "secure": settings.auth_cookie_secure,
        "samesite": settings.auth_cookie_samesite,
        "path": "/",
    }
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=access_token,
        httponly=True,
        **cookie_options,
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        **cookie_options,
    )
    response.headers["Cache-Control"] = "no-store"


@router.post(
    "/login",
    response_model=UserRead,
    summary="Ouvrir une session",
    responses={
        429: {"description": "Limite de connexions atteinte; consulter Retry-After."},
        503: {"description": "Redis, requis pour limiter les essais, est indisponible."},
    },
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserRead:
    normalized_email = str(payload.email).strip().casefold()
    enforce_rate_limit(
        request,
        settings,
        action="login",
        ip_limit=settings.auth_rate_limit_per_ip,
        subject=normalized_email,
        subject_limit=settings.auth_rate_limit_per_email,
        window_seconds=settings.auth_rate_window_seconds,
    )
    user = session.scalar(
        select(User)
        .where(User.email == normalized_email)
        .options(
            selectinload(User.role_assignments)
            .selectinload(UserRole.role)
        )
        # Verrou de ligne : deux essais simultanés ne peuvent plus lire le même compteur d'échecs.
        .with_for_update()
    )
    now = datetime.now(UTC)
    invalid = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Identifiants invalides ou compte indisponible.",
    )
    if user is None:
        # Même coût de calcul que pour un vrai compte : pas d'oracle d'existence par le temps de réponse.
        verify_password_dummy(payload.password.get_secret_value())
        raise invalid

    password_ok = verify_password(payload.password.get_secret_value(), user.password_hash)
    if user.locked_until is not None:
        lock_until = user.locked_until
        if lock_until.tzinfo is None:
            lock_until = lock_until.replace(tzinfo=UTC)
        if lock_until > now:
            # Le blocage n'est révélé qu'à qui connaît le mot de passe : sans lui, réponse uniforme,
            # et un attaquant ne peut ni repérer les comptes bloqués ni prolonger le blocage.
            if password_ok and user.account_status == AccountStatus.ACTIVE:
                raise HTTPException(
                    status_code=status.HTTP_423_LOCKED,
                    detail="Compte temporairement bloqué après plusieurs échecs.",
                )
            raise invalid
        user.locked_until = None
        user.failed_login_attempts = 0

    if user.account_status != AccountStatus.ACTIVE or not password_ok:
        if user.account_status == AccountStatus.ACTIVE:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= MAX_LOGIN_ATTEMPTS:
                user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
        session.commit()
        raise invalid

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    session.flush()
    csrf_token = token_urlsafe(32)
    access_token = create_access_token(
        user_id=user.id,
        token_version=user.token_version,
        csrf_token=csrf_token,
        settings=settings,
    )
    session.commit()
    set_session_cookies(
        response,
        access_token=access_token,
        csrf_token=csrf_token,
        settings=settings,
    )
    return serialize_user(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Fermer la session")
def logout(
    response: Response,
    user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    user.token_version += 1
    session.commit()
    response.delete_cookie(
        key=settings.auth_cookie_name,
        path="/",
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path="/",
        secure=settings.auth_cookie_secure,
        httponly=False,
        samesite=settings.auth_cookie_samesite,
    )
    response.headers["Cache-Control"] = "no-store"
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserRead, summary="Consulter la session active")
def read_current_user(user: CurrentUser) -> UserRead:
    return serialize_user(user)


@router.get(
    "/csrf",
    response_model=CsrfTokenRead,
    summary="Lire le jeton CSRF courant pour Swagger",
    description=(
        "Après connexion, renvoie le contenu du cookie CSRF sous authentification. "
        "Copie `csrf_token` dans l’en-tête `X-CSRF-Token` des requêtes POST/PATCH/DELETE."
    ),
)
def read_csrf_token(
    request: Request,
    response: Response,
    _: CurrentUser,
    settings: Annotated[Settings, Depends(get_settings)],
) -> CsrfTokenRead:
    access_token = request.cookies.get(settings.auth_cookie_name, "")
    csrf_token = request.cookies.get(settings.csrf_cookie_name, "")
    try:
        claims = decode_access_token(access_token, settings)
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail="Session invalide ou expirée.") from exc
    signed_csrf = str(claims.get("csrf", ""))
    if not csrf_token or not compare_digest(csrf_token, signed_csrf):
        raise HTTPException(
            status_code=403,
            detail="Cookie CSRF absent ou désynchronisé; reconnecte-toi.",
        )
    response.headers["Cache-Control"] = "no-store"
    return CsrfTokenRead(
        cookie_name=settings.csrf_cookie_name,
        header_name="X-CSRF-Token",
        csrf_token=csrf_token,
    )
