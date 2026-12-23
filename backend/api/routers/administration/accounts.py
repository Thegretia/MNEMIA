"""Administration des comptes (BF25) et des rôles (BF26)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Query, status

from backend.api.routers.administration.common import (
    AUTH_ERRORS,
    AdminUser,
    DbSession,
    call_service,
)
from backend.db.models.identity import User
from backend.domain.enums import AccountStatus
from backend.schemas.admin.accounts import (
    AccountStatusChange,
    AdminUserPage,
    AdminUserRead,
    RoleCode,
    RoleGrant,
    StaffAccountCreate,
)
from backend.services.admin import account_queries, accounts, role_assignments
from backend.services.admin.account_queries import serialize_admin_user
from backend.services.email import (
    Mailer,
    account_rejected_message,
    account_validated_message,
    get_mailer,
    send_safely,
)


router = APIRouter(prefix="/admin", tags=["Administration"])

NOT_FOUND = {404: {"description": "Compte introuvable."}}
CONFLICT = {409: {"description": "État incompatible avec l’action demandée."}}
OptionalReason = Annotated[AccountStatusChange | None, Body()]
MailerDep = Annotated[Mailer, Depends(get_mailer)]


def _target(session: DbSession, user_id: UUID) -> User:
    return call_service(account_queries.get_user_or_404, session, user_id)


def _reason(payload: AccountStatusChange | None) -> str | None:
    return payload.reason if payload else None


# --- BF25 : comptes -----------------------------------------------------------------------------


@router.get(
    "/users",
    response_model=AdminUserPage,
    summary="Lister les comptes",
    description="Filtre par état, par rôle attribué ou par texte (nom, e-mail, matricule).",
    responses=AUTH_ERRORS,
)
def list_users(
    _: AdminUser,
    session: DbSession,
    account_status: Annotated[AccountStatus | None, Query(alias="status")] = None,
    role: Annotated[str | None, Query(max_length=50)] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AdminUserPage:
    users, total = account_queries.list_users(
        session, status=account_status, role_code=role, query=q, page=page, page_size=page_size
    )
    return AdminUserPage(
        items=[serialize_admin_user(user) for user in users],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/users/{user_id}",
    response_model=AdminUserRead,
    summary="Consulter un compte",
    responses={**AUTH_ERRORS, **NOT_FOUND},
)
def read_user(user_id: UUID, _: AdminUser, session: DbSession) -> AdminUserRead:
    return serialize_admin_user(_target(session, user_id))


@router.post(
    "/users/staff",
    response_model=AdminUserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un compte du personnel",
    description=(
        "Crée un compte actif du personnel administratif (rôle `admin_staff` par défaut). "
        "Attribuer `administrator` ou `super_admin` exige de posséder soi-même ce rôle."
    ),
    responses={
        **AUTH_ERRORS,
        409: {"description": "Adresse ou matricule déjà utilisé."},
        422: {"description": "Données invalides ou mot de passe trop faible."},
    },
)
def create_staff_account(
    payload: StaffAccountCreate, actor: AdminUser, session: DbSession
) -> AdminUserRead:
    return serialize_admin_user(
        call_service(accounts.create_staff_account, session, actor, payload)
    )


@router.post(
    "/users/{user_id}/validate",
    response_model=AdminUserRead,
    summary="Valider un compte en attente",
    description=(
        "Active un compte inscrit (étudiant ou enseignant). L’adresse doit avoir été confirmée, "
        "sauf si `force=true`."
    ),
    responses={**AUTH_ERRORS, **NOT_FOUND, **CONFLICT},
)
def validate_user(
    user_id: UUID,
    actor: AdminUser,
    session: DbSession,
    background: BackgroundTasks,
    mailer: MailerDep,
    force: Annotated[bool, Query(description="Valider sans confirmation d’adresse.")] = False,
    payload: OptionalReason = None,
) -> AdminUserRead:
    target = _target(session, user_id)
    user = call_service(
        accounts.validate_account, session, actor, target, force=force, reason=_reason(payload)
    )
    if user.email_verified_at is not None:
        background.add_task(
            send_safely,
            mailer,
            account_validated_message(to=user.email, full_name=user.full_name),
        )
    return serialize_admin_user(user)


@router.post(
    "/users/{user_id}/reject",
    response_model=AdminUserRead,
    summary="Refuser une inscription en attente",
    description=(
        "Refuse uniquement un compte en attente. Le compte passe à l’état désactivé, "
        "une notification est enregistrée et un e-mail est envoyé si l’adresse a été confirmée."
    ),
    responses={**AUTH_ERRORS, **NOT_FOUND, **CONFLICT},
)
def reject_user(
    user_id: UUID,
    actor: AdminUser,
    session: DbSession,
    background: BackgroundTasks,
    mailer: MailerDep,
    payload: OptionalReason = None,
) -> AdminUserRead:
    target = _target(session, user_id)
    user = call_service(accounts.reject_account, session, actor, target, reason=_reason(payload))
    if user.email_verified_at is not None:
        background.add_task(
            send_safely,
            mailer,
            account_rejected_message(
                to=user.email,
                full_name=user.full_name,
                reason=_reason(payload),
            ),
        )
    return serialize_admin_user(user)


@router.post(
    "/users/{user_id}/deactivate",
    response_model=AdminUserRead,
    summary="Désactiver un compte",
    description="Bloque la connexion et révoque immédiatement les sessions ouvertes.",
    responses={**AUTH_ERRORS, **NOT_FOUND, **CONFLICT},
)
def deactivate_user(
    user_id: UUID, actor: AdminUser, session: DbSession, payload: OptionalReason = None
) -> AdminUserRead:
    target = _target(session, user_id)
    user = call_service(
        accounts.deactivate_account, session, actor, target, reason=_reason(payload)
    )
    return serialize_admin_user(user)


@router.post(
    "/users/{user_id}/reactivate",
    response_model=AdminUserRead,
    summary="Réactiver un compte désactivé",
    description=(
        "Un compte dont l’adresse n’a jamais été confirmée n’est réactivé qu’avec `force=true`."
    ),
    responses={**AUTH_ERRORS, **NOT_FOUND, **CONFLICT},
)
def reactivate_user(
    user_id: UUID,
    actor: AdminUser,
    session: DbSession,
    payload: OptionalReason = None,
    force: Annotated[bool, Query(description="Réactiver sans confirmation d’adresse.")] = False,
) -> AdminUserRead:
    target = _target(session, user_id)
    user = call_service(
        accounts.reactivate_account, session, actor, target, force=force, reason=_reason(payload)
    )
    return serialize_admin_user(user)


@router.post(
    "/users/{user_id}/unlock",
    response_model=AdminUserRead,
    summary="Débloquer un compte après des échecs de connexion",
    responses={**AUTH_ERRORS, **NOT_FOUND},
)
def unlock_user(user_id: UUID, actor: AdminUser, session: DbSession) -> AdminUserRead:
    target = _target(session, user_id)
    return serialize_admin_user(call_service(accounts.unlock_account, session, actor, target))


@router.delete(
    "/users/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un compte",
    description=(
        "Suppression définitive, refusée si le compte a importé des documents : "
        "il faut alors le désactiver."
    ),
    responses={**AUTH_ERRORS, **NOT_FOUND, 409: {"description": "Suppression refusée."}},
)
def delete_user(user_id: UUID, actor: AdminUser, session: DbSession) -> None:
    target = _target(session, user_id)
    call_service(accounts.delete_account, session, actor, target)


# --- BF26 : rôles ---------------------------------------------------------------------------------


@router.post(
    "/users/{user_id}/roles",
    response_model=AdminUserRead,
    summary="Attribuer un rôle",
    description=(
        "Un utilisateur peut cumuler plusieurs rôles. Les rôles de gestion "
        "(`admin_staff`, `administrator`, `super_admin`) ne peuvent être attribués que par "
        "quelqu’un qui les possède."
    ),
    responses={**AUTH_ERRORS, **NOT_FOUND, 409: {"description": "Rôle déjà attribué."}},
)
def grant_role(
    user_id: UUID, payload: RoleGrant, actor: AdminUser, session: DbSession
) -> AdminUserRead:
    target = _target(session, user_id)
    return serialize_admin_user(
        call_service(role_assignments.grant_role, session, actor, target, payload.role_code)
    )


@router.delete(
    "/users/{user_id}/roles/{role_code}",
    response_model=AdminUserRead,
    summary="Retirer un rôle",
    description=(
        "Le retrait est conservé dans l’historique des attributions. Un compte garde au moins "
        "un rôle, et il reste toujours un super administrateur actif."
    ),
    responses={
        **AUTH_ERRORS,
        404: {"description": "Compte ou attribution introuvable."},
        409: {"description": "Retrait refusé."},
    },
)
def revoke_role(
    user_id: UUID, role_code: RoleCode, actor: AdminUser, session: DbSession
) -> AdminUserRead:
    target = _target(session, user_id)
    return serialize_admin_user(
        call_service(role_assignments.revoke_role, session, actor, target, role_code)
    )
