"""Routes du profil de l’utilisateur connecté (BF05)."""

from secrets import token_urlsafe
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from backend.api.dependencies import CurrentUser
from backend.api.rate_limits import per_user_rate_limit
from backend.api.routers.auth import set_session_cookies
from backend.core.config import Settings, get_settings
from backend.core.security import create_access_token
from backend.db.models.identity import User
from backend.db.session import get_db
from backend.schemas.account import (
    MessageResponse,
    PasswordChangeRequest,
    ProfileRead,
    ProfileUpdate,
)
from backend.services import accounts
from backend.services.email import Mailer, get_mailer, send_safely
from backend.services.roles import effective_role_codes


router = APIRouter(prefix="/profile", tags=["Profil"])

DbSession = Annotated[Session, Depends(get_db)]
ERROR = {"description": "Message d’erreur en français", "model": MessageResponse}


def serialize_profile(user: User) -> ProfileRead:
    return ProfileRead(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        matricule=user.matricule,
        grade=user.grade,
        account_status=user.account_status.value,
        email_verified_at=user.email_verified_at,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        roles=sorted(effective_role_codes(user)),
    )


@router.get("", response_model=ProfileRead, summary="Consulter son profil")
def read_profile(user: CurrentUser) -> ProfileRead:
    return serialize_profile(user)


@router.patch(
    "",
    response_model=ProfileRead,
    summary="Modifier son profil",
    description=(
        "Modifie le nom complet, le matricule (étudiant) ou le grade (enseignant). Seuls les "
        "champs envoyés changent. L’adresse électronique n’est pas modifiable ici. "
        "Requiert l’en-tête `X-CSRF-Token`."
    ),
    responses={409: ERROR, 422: {"description": "Données invalides"}},
)
def update_profile(payload: ProfileUpdate, user: CurrentUser, session: DbSession) -> ProfileRead:
    try:
        accounts.update_profile(session, user, payload)
    except accounts.AccountError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return serialize_profile(user)


@router.post(
    "/password",
    response_model=MessageResponse,
    summary="Changer son mot de passe",
    description=(
        "Vérifie le mot de passe actuel, enregistre le nouveau et ferme les **autres** "
        "sessions; la session courante reçoit de nouveaux cookies (donc un nouveau jeton "
        "CSRF à relire dans le cookie `mnemia_csrf`). Requiert l’en-tête `X-CSRF-Token`."
    ),
    dependencies=[
        per_user_rate_limit(
            "password_change", "password_change_rate_limit_per_user", "password_change_rate_window_seconds"
        )
    ],
    responses={
        400: ERROR,
        422: {"description": "Mot de passe trop faible"},
        429: {"description": "Trop d’essais : réessaie après le délai indiqué."},
    },
)
def change_password(
    payload: PasswordChangeRequest,
    response: Response,
    background: BackgroundTasks,
    user: CurrentUser,
    session: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    mailer: Annotated[Mailer, Depends(get_mailer)],
) -> MessageResponse:
    try:
        notice = accounts.change_password(session, user, payload)
    except accounts.AccountError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    csrf_token = token_urlsafe(32)
    access_token = create_access_token(
        user_id=user.id,
        token_version=user.token_version,
        csrf_token=csrf_token,
        settings=settings,
    )
    set_session_cookies(
        response, access_token=access_token, csrf_token=csrf_token, settings=settings
    )
    background.add_task(send_safely, mailer, notice)
    return MessageResponse(message="Mot de passe modifié. Les autres sessions ont été fermées.")
