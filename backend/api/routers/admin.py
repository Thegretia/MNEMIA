from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.dependencies import require_roles
from backend.db.models.identity import Role, User
from backend.db.session import get_db
from backend.schemas.auth import RoleRead


router = APIRouter(prefix="/admin", tags=["Administration"])
AdminUser = Annotated[User, Depends(require_roles("administrator", "super_admin"))]


@router.get("/roles", response_model=list[RoleRead], summary="Lister les rôles")
def list_roles(
    _: AdminUser,
    session: Annotated[Session, Depends(get_db)],
) -> list[Role]:
    return list(session.scalars(select(Role).order_by(Role.code)).all())


# Routes d’administration (comptes, rôles, listes de référence, statistiques, journal),
# rangées dans le paquet ``administration`` et exposées par ce routeur, déjà enregistré.
from backend.api.routers.administration import router as administration_router  # noqa: E402

_roles_router = router
router = APIRouter()
router.include_router(_roles_router)
router.include_router(administration_router)
