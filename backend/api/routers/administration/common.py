"""Dépendances et utilitaires partagés par les routes d’administration."""

from collections.abc import Callable
from typing import Annotated, TypeVar

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from backend.api.dependencies import require_roles
from backend.db.models.identity import User
from backend.db.session import get_db
from backend.services.admin.common import AdminError


T = TypeVar("T")

AdminUser = Annotated[User, Depends(require_roles("administrator", "super_admin"))]
"""Administrateur (ou super administrateur)."""

StaffUser = Annotated[User, Depends(require_roles("admin_staff"))]
"""Personnel administratif, et donc administrateur par héritage."""

DbSession = Annotated[Session, Depends(get_db)]

AUTH_ERRORS = {
    401: {"description": "Session absente ou expirée."},
    403: {"description": "Rôle insuffisant ou jeton CSRF invalide."},
}


def call_service(function: Callable[..., T], *args, **kwargs) -> T:
    """Appelle un service d’administration et traduit ses refus métier en réponses HTTP."""
    try:
        return function(*args, **kwargs)
    except AdminError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
