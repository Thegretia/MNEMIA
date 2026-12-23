"""Routes publiques : inscription, confirmation d’adresse et mot de passe oublié."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.db.session import get_db
from backend.schemas.account import (
    EmailConfirmationRequest,
    EmailConfirmationResponse,
    EmailOnlyRequest,
    MessageResponse,
    PasswordResetRequest,
    RegistrationRequest,
    RegistrationResponse,
)
from backend.services import accounts
from backend.services.email import Mailer, get_mailer, send_safely
from backend.services.rate_limit import enforce_rate_limit


router = APIRouter(prefix="/auth", tags=["Inscription et mot de passe oublié"])

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
MailerDep = Annotated[Mailer, Depends(get_mailer)]

ERROR = {"description": "Message d’erreur en français", "model": MessageResponse}
GENERIC_RESEND = (
    "Si un compte en attente de confirmation correspond à cette adresse, "
    "un nouveau lien vient d’être envoyé."
)
GENERIC_FORGOT = (
    "Si un compte correspond à cette adresse, un lien de réinitialisation vient d’être envoyé."
)


def _http_error(exc: accounts.AccountError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=RegistrationResponse,
    summary="S’inscrire comme étudiant ou enseignant",
    description=(
        "BF01. Crée un compte **en attente** avec le rôle `student` (matricule requis) ou "
        "`teacher` (grade requis), puis envoie un lien de confirmation par e-mail. "
        "Le compte ne permet pas de se connecter tant qu’il n’est pas confirmé puis validé "
        "par un administrateur. Mot de passe : au moins 10 caractères, une lettre et un chiffre."
    ),
    responses={
        409: ERROR,
        422: {"description": "Données invalides"},
        429: {"description": "Limite d’inscriptions atteinte; consulter Retry-After."},
        503: {"description": "Redis, requis pour limiter les essais, est indisponible."},
    },
)
def register(
    payload: RegistrationRequest,
    request: Request,
    background: BackgroundTasks,
    session: DbSession,
    settings: AppSettings,
    mailer: MailerDep,
) -> RegistrationResponse:
    enforce_rate_limit(
        request,
        settings,
        action="register",
        ip_limit=settings.registration_rate_limit_per_ip,
        subject=str(payload.email).strip().casefold(),
        subject_limit=settings.registration_rate_limit_per_email,
        window_seconds=settings.registration_rate_window_seconds,
    )
    try:
        user = accounts.register_user(session, payload)
    except accounts.AccountError as exc:
        raise _http_error(exc) from exc
    background.add_task(send_safely, mailer, accounts.build_confirmation_email(user, settings))
    return RegistrationResponse(
        id=user.id,
        email=user.email,
        profile_type=payload.profile_type,
        account_status=user.account_status.value,
        message=(
            "Inscription enregistrée. Confirme ton adresse avec le lien reçu par e-mail; "
            "ton compte sera ensuite validé par un administrateur."
        ),
    )


@router.post(
    "/email/confirm",
    response_model=EmailConfirmationResponse,
    summary="Confirmer son adresse électronique",
    description=(
        "BF02. Reçoit le jeton du lien envoyé par e-mail. L’adresse est marquée confirmée; "
        "le compte reste **en attente** jusqu’à la validation par un administrateur. "
        "Rappeler la route avec un jeton déjà utilisé ne change rien."
    ),
    responses={400: ERROR},
)
def confirm_email(
    payload: EmailConfirmationRequest, session: DbSession, settings: AppSettings
) -> EmailConfirmationResponse:
    try:
        user = accounts.confirm_email(session, payload.token, settings)
    except accounts.AccountError as exc:
        raise _http_error(exc) from exc
    if user.account_status.value == "active":
        message = "Adresse confirmée. Ton compte est actif : tu peux te connecter."
    else:
        message = "Adresse confirmée. Ton compte attend maintenant la validation d’un administrateur."
    return EmailConfirmationResponse(
        email=user.email,
        email_verified_at=user.email_verified_at,
        account_status=user.account_status.value,
        message=message,
    )


@router.post(
    "/email/resend-confirmation",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=MessageResponse,
    summary="Renvoyer le lien de confirmation",
    description=(
        "Réponse identique que l’adresse existe ou non, pour ne pas révéler les comptes inscrits."
    ),
    responses={
        429: {"description": "Limite d’envoi atteinte; consulter Retry-After."},
        503: {"description": "Redis, requis pour limiter les essais, est indisponible."},
    },
)
def resend_confirmation(
    payload: EmailOnlyRequest,
    request: Request,
    background: BackgroundTasks,
    session: DbSession,
    settings: AppSettings,
    mailer: MailerDep,
) -> MessageResponse:
    enforce_rate_limit(
        request,
        settings,
        action="resend-confirmation",
        ip_limit=settings.email_rate_limit_per_ip,
        subject=str(payload.email).strip().casefold(),
        subject_limit=settings.email_rate_limit_per_email,
        window_seconds=settings.email_rate_window_seconds,
    )
    message = accounts.confirmation_email_to_resend(session, payload.email, settings)
    if message is not None:
        background.add_task(send_safely, mailer, message)
    return MessageResponse(message=GENERIC_RESEND)


@router.post(
    "/password/forgot",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=MessageResponse,
    summary="Demander la réinitialisation du mot de passe",
    description=(
        "BF03. Envoie un lien valable 30 minutes (configurable) et utilisable une seule fois. "
        "Réponse identique que l’adresse existe ou non."
    ),
    responses={
        429: {"description": "Limite d’envoi atteinte; consulter Retry-After."},
        503: {"description": "Redis, requis pour limiter les essais, est indisponible."},
    },
)
def forgot_password(
    payload: EmailOnlyRequest,
    request: Request,
    background: BackgroundTasks,
    session: DbSession,
    settings: AppSettings,
    mailer: MailerDep,
) -> MessageResponse:
    enforce_rate_limit(
        request,
        settings,
        action="password-forgot",
        ip_limit=settings.email_rate_limit_per_ip,
        subject=str(payload.email).strip().casefold(),
        subject_limit=settings.email_rate_limit_per_email,
        window_seconds=settings.email_rate_window_seconds,
    )
    message = accounts.reset_email_for(session, payload.email, settings)
    if message is not None:
        background.add_task(send_safely, mailer, message)
    return MessageResponse(message=GENERIC_FORGOT)


@router.post(
    "/password/reset",
    response_model=MessageResponse,
    summary="Choisir un nouveau mot de passe avec le lien reçu",
    description=(
        "BF03. Remplace le mot de passe, ferme toutes les sessions ouvertes et lève un "
        "éventuel blocage après cinq échecs. Le lien devient inutilisable."
    ),
    responses={400: ERROR, 422: {"description": "Mot de passe trop faible"}},
)
def reset_password(
    payload: PasswordResetRequest,
    background: BackgroundTasks,
    session: DbSession,
    settings: AppSettings,
    mailer: MailerDep,
) -> MessageResponse:
    try:
        user = accounts.reset_password(
            session, payload.token, payload.new_password.get_secret_value(), settings
        )
    except accounts.AccountError as exc:
        raise _http_error(exc) from exc
    background.add_task(send_safely, mailer, accounts.password_changed_notice(user))
    return MessageResponse(
        message="Mot de passe modifié. Tu peux te connecter avec ton nouveau mot de passe."
    )
