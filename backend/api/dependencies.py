from collections.abc import Callable
from hmac import compare_digest
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, Header, HTTPException, Request, Security, status
from fastapi.security import APIKeyCookie
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.core.config import Settings, get_settings
from backend.core.security import decode_access_token
from backend.db.models.identity import Role, User, UserRole
from backend.db.session import get_db
from backend.domain.enums import AccountStatus
from backend.services.roles import effective_role_codes
from backend.storage import PrivateStorage, local_storage_for


def get_storage(settings: Annotated[Settings, Depends(get_settings)]) -> PrivateStorage:
    """Stockage privé des fichiers ; remplaçable (tests, stockage objet) via dependency_overrides."""
    return local_storage_for(settings.storage_root)


def cookie_scheme(settings: Settings) -> APIKeyCookie:
    return APIKeyCookie(
        name=settings.auth_cookie_name,
        scheme_name="MNEMIA access cookie",
        description="Connecte-toi via POST /api/v1/auth/login; le cookie est posé par l’API.",
        auto_error=False,
    )


def get_current_user(
    request: Request,
    session: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    token: Annotated[str | None, Security(cookie_scheme(get_settings()))],
    csrf_header: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> User:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise.",
            headers={"WWW-Authenticate": "Cookie"},
        )
    try:
        payload = decode_access_token(token, settings)
        user_id = UUID(str(payload["sub"]))
        token_version = int(payload["ver"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalide ou expirée.",
            headers={"WWW-Authenticate": "Cookie"},
        ) from exc

    user = session.scalar(
        select(User)
        .where(User.id == user_id)
        .options(
            selectinload(User.role_assignments)
            .selectinload(UserRole.role)
            .selectinload(Role.parent_role)
            .selectinload(Role.parent_role)
        )
    )
    if user is None or user.account_status != AccountStatus.ACTIVE:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session invalide.")
    if user.token_version != token_version:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session révoquée.")

    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        csrf_cookie = request.cookies.get(settings.csrf_cookie_name, "")
        csrf_header = csrf_header or ""
        csrf_claim = str(payload.get("csrf", ""))
        if not csrf_cookie or not csrf_header:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Jeton CSRF manquant.")
        if not (
            compare_digest(csrf_cookie, csrf_header)
            and compare_digest(csrf_claim, csrf_header)
        ):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Jeton CSRF invalide.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*allowed_roles: str) -> Callable[..., User]:
    def dependency(user: CurrentUser) -> User:
        if not effective_role_codes(user).intersection(allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Ton rôle ne permet pas cette action.",
            )
        return user

    return dependency
