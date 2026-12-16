from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.dependencies import require_roles
from backend.api.routers import references, stats
from backend.db.models.identity import Role, User
from backend.db.session import get_db
from backend.domain.enums import AccountStatus
from backend.schemas.admin import (
    AccountStatusChange,
    AdminUserPage,
    AuditLogPage,
    AdminUserRead,
    RoleCode,
    RoleGrant,
    StaffAccountCreate,
)
from backend.schemas.auth import RoleRead
from backend.services import admin_accounts, audit_journal
from backend.services.admin_accounts import AdminError, serialize_admin_user


admin_router = APIRouter(prefix="/admin", tags=["Administration"])
AdminUser = Annotated[User, Depends(require_roles("administrator", "super_admin"))]
DbSession = Annotated[Session, Depends(get_db)]

ADMIN_ERRORS = {
    401: {"description": "Session absente ou expirée."},
    403: {"description": "Rôle insuffisant ou jeton CSRF invalide."},
}


def _http_error(exc: AdminError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail)


def _target(session: Session, user_id: UUID) -> User:
    try:
        return admin_accounts.get_user_or_404(session, user_id)
    except AdminError as exc:
        raise _http_error(exc) from exc


@admin_router.get("/roles", response_model=list[RoleRead], summary="Lister les rôles")
def list_roles(
    _: AdminUser,
    session: Annotated[Session, Depends(get_db)],
) -> list[Role]:
    return list(session.scalars(select(Role).order_by(Role.code)).all())


# --- BF25 : comptes -----------------------------------------------------------------------------


@admin_router.get(
    "/users",
    response_model=AdminUserPage,
    summary="Lister les comptes",
    description="Filtre par état, par rôle attribué ou par texte (nom, e-mail, matricule).",
    responses=ADMIN_ERRORS,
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
    users, total = admin_accounts.list_users(
        session, status=account_status, role_code=role, query=q, page=page, page_size=page_size
    )
    return AdminUserPage(
        items=[serialize_admin_user(user) for user in users],
        total=total,
        page=page,
        page_size=page_size,
    )


@admin_router.get(
    "/users/{user_id}",
    response_model=AdminUserRead,
    summary="Consulter un compte",
    responses={**ADMIN_ERRORS, 404: {"description": "Compte introuvable."}},
)
def read_user(user_id: UUID, _: AdminUser, session: DbSession) -> AdminUserRead:
    return serialize_admin_user(_target(session, user_id))


@admin_router.post(
    "/users/staff",
    response_model=AdminUserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un compte du personnel",
    description=(
        "Crée un compte actif du personnel administratif (rôle `admin_staff` par défaut). "
        "Attribuer `administrator` ou `super_admin` exige de posséder soi-même ce rôle."
    ),
    responses={
        **ADMIN_ERRORS,
        409: {"description": "Adresse ou matricule déjà utilisé."},
        422: {"description": "Données invalides ou mot de passe trop faible."},
    },
)
def create_staff_account(
    payload: StaffAccountCreate, actor: AdminUser, session: DbSession
) -> AdminUserRead:
    try:
        user = admin_accounts.create_staff_account(session, actor, payload)
    except AdminError as exc:
        raise _http_error(exc) from exc
    return serialize_admin_user(user)


@admin_router.post(
    "/users/{user_id}/validate",
    response_model=AdminUserRead,
    summary="Valider un compte en attente",
    description=(
        "Active un compte inscrit (étudiant ou enseignant). L’adresse doit avoir été confirmée, "
        "sauf si `force=true`."
    ),
    responses={**ADMIN_ERRORS, 404: {"description": "Compte introuvable."}, 409: {"description": "État incompatible."}},
)
def validate_user(
    user_id: UUID,
    actor: AdminUser,
    session: DbSession,
    force: Annotated[bool, Query(description="Valider sans confirmation d’adresse.")] = False,
    payload: Annotated[AccountStatusChange | None, Body()] = None,
) -> AdminUserRead:
    target = _target(session, user_id)
    try:
        user = admin_accounts.validate_account(
            session, actor, target, force=force, reason=payload.reason if payload else None
        )
    except AdminError as exc:
        raise _http_error(exc) from exc
    return serialize_admin_user(user)


@admin_router.post(
    "/users/{user_id}/deactivate",
    response_model=AdminUserRead,
    summary="Désactiver un compte",
    description="Bloque la connexion et révoque immédiatement les sessions ouvertes.",
    responses={**ADMIN_ERRORS, 404: {"description": "Compte introuvable."}, 409: {"description": "État incompatible."}},
)
def deactivate_user(
    user_id: UUID,
    actor: AdminUser,
    session: DbSession,
    payload: Annotated[AccountStatusChange | None, Body()] = None,
) -> AdminUserRead:
    target = _target(session, user_id)
    try:
        user = admin_accounts.deactivate_account(
            session, actor, target, reason=payload.reason if payload else None
        )
    except AdminError as exc:
        raise _http_error(exc) from exc
    return serialize_admin_user(user)


@admin_router.post(
    "/users/{user_id}/reactivate",
    response_model=AdminUserRead,
    summary="Réactiver un compte désactivé",
    responses={**ADMIN_ERRORS, 404: {"description": "Compte introuvable."}, 409: {"description": "État incompatible."}},
)
def reactivate_user(
    user_id: UUID,
    actor: AdminUser,
    session: DbSession,
    payload: Annotated[AccountStatusChange | None, Body()] = None,
) -> AdminUserRead:
    target = _target(session, user_id)
    try:
        user = admin_accounts.reactivate_account(
            session, actor, target, reason=payload.reason if payload else None
        )
    except AdminError as exc:
        raise _http_error(exc) from exc
    return serialize_admin_user(user)


@admin_router.post(
    "/users/{user_id}/unlock",
    response_model=AdminUserRead,
    summary="Débloquer un compte après des échecs de connexion",
    responses={**ADMIN_ERRORS, 404: {"description": "Compte introuvable."}},
)
def unlock_user(user_id: UUID, actor: AdminUser, session: DbSession) -> AdminUserRead:
    target = _target(session, user_id)
    try:
        user = admin_accounts.unlock_account(session, actor, target)
    except AdminError as exc:
        raise _http_error(exc) from exc
    return serialize_admin_user(user)


@admin_router.delete(
    "/users/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un compte",
    description=(
        "Suppression définitive, refusée si le compte a importé des documents : "
        "il faut alors le désactiver."
    ),
    responses={**ADMIN_ERRORS, 404: {"description": "Compte introuvable."}, 409: {"description": "Suppression refusée."}},
)
def delete_user(user_id: UUID, actor: AdminUser, session: DbSession) -> None:
    target = _target(session, user_id)
    try:
        admin_accounts.delete_account(session, actor, target)
    except AdminError as exc:
        raise _http_error(exc) from exc


# --- BF26 : rôles ---------------------------------------------------------------------------------


@admin_router.post(
    "/users/{user_id}/roles",
    response_model=AdminUserRead,
    summary="Attribuer un rôle",
    description=(
        "Un utilisateur peut cumuler plusieurs rôles. Les rôles de gestion "
        "(`admin_staff`, `administrator`, `super_admin`) ne peuvent être attribués que par "
        "quelqu’un qui les possède."
    ),
    responses={**ADMIN_ERRORS, 404: {"description": "Compte introuvable."}, 409: {"description": "Rôle déjà attribué."}},
)
def grant_role(
    user_id: UUID, payload: RoleGrant, actor: AdminUser, session: DbSession
) -> AdminUserRead:
    target = _target(session, user_id)
    try:
        user = admin_accounts.grant_role(session, actor, target, payload.role_code)
    except AdminError as exc:
        raise _http_error(exc) from exc
    return serialize_admin_user(user)


@admin_router.delete(
    "/users/{user_id}/roles/{role_code}",
    response_model=AdminUserRead,
    summary="Retirer un rôle",
    description=(
        "Le retrait est conservé dans l’historique des attributions. Un compte garde au moins "
        "un rôle, et il reste toujours un super administrateur actif."
    ),
    responses={**ADMIN_ERRORS, 404: {"description": "Compte ou attribution introuvable."}, 409: {"description": "Retrait refusé."}},
)
def revoke_role(
    user_id: UUID, role_code: RoleCode, actor: AdminUser, session: DbSession
) -> AdminUserRead:
    target = _target(session, user_id)
    try:
        user = admin_accounts.revoke_role(session, actor, target, role_code)
    except AdminError as exc:
        raise _http_error(exc) from exc
    return serialize_admin_user(user)


# --- BF28 : journal des actions sensibles ---------------------------------------------------------


@admin_router.get(
    "/audit-logs",
    response_model=AuditLogPage,
    summary="Consulter le journal des actions sensibles",
    description=(
        "Entrées les plus récentes d’abord. `action` accepte un nom exact "
        "(`account.deactivated`) ou un préfixe terminé par un point (`account.`)."
    ),
    responses=ADMIN_ERRORS,
)
def list_audit_logs(
    _: AdminUser,
    session: DbSession,
    action: Annotated[str | None, Query(max_length=100)] = None,
    actor_id: Annotated[UUID | None, Query()] = None,
    target_type: Annotated[str | None, Query(max_length=100)] = None,
    target_id: Annotated[str | None, Query(max_length=100)] = None,
    outcome: Annotated[str | None, Query(max_length=40)] = None,
    date_from: Annotated[datetime | None, Query(description="ISO 8601, inclus.")] = None,
    date_to: Annotated[datetime | None, Query(description="ISO 8601, inclus.")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> AuditLogPage:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from doit précéder date_to.")
    items, total = audit_journal.search_audit_logs(
        session,
        action=action,
        actor_id=actor_id,
        target_type=target_type,
        target_id=target_id,
        outcome=outcome,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return AuditLogPage(items=items, total=total, page=page, page_size=page_size)


@admin_router.get(
    "/audit-logs/actions",
    response_model=list[str],
    summary="Lister les types d’action présents dans le journal",
    responses=ADMIN_ERRORS,
)
def list_audit_actions(_: AdminUser, session: DbSession) -> list[str]:
    return audit_journal.list_audit_actions(session)


# --- Enregistrement ------------------------------------------------------------------------------
# main.py n’inclut que ``admin.router`` : les routeurs des listes de référence et des statistiques
# y sont rattachés ici, avec leurs propres préfixes (/references, /stats).
router = APIRouter()
router.include_router(admin_router)
router.include_router(references.router)
router.include_router(stats.router)
