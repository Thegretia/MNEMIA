from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from backend.api.routers.administration.common import AUTH_ERRORS, DbSession, StaffUser
from backend.schemas.admin.stats import AdminStatsOverview
from backend.services.admin.stats import compute_overview


router = APIRouter(prefix="/stats", tags=["Statistiques"])


@router.get(
    "/overview",
    response_model=AdminStatsOverview,
    summary="Statistiques administratives",
    description=(
        "Mémoires par année, filière, encadrant, état de publication et confidentialité; "
        "comptes par état et par rôle; imports et traitements par état. Réservé au personnel "
        "administratif (et donc à l’administrateur, par héritage)."
    ),
    responses={
        **AUTH_ERRORS,
        422: {"description": "Intervalle d’années invalide."},
    },
)
def stats_overview(
    _: StaffUser,
    session: DbSession,
    year_from: Annotated[int | None, Query(ge=1950, le=2100)] = None,
    year_to: Annotated[int | None, Query(ge=1950, le=2100)] = None,
    program_id: Annotated[UUID | None, Query()] = None,
    supervisor_limit: Annotated[
        int, Query(ge=1, le=200, description="Nombre maximal d’encadrants listés.")
    ] = 20,
) -> AdminStatsOverview:
    if year_from is not None and year_to is not None and year_from > year_to:
        raise HTTPException(status_code=422, detail="year_from doit précéder year_to.")
    return compute_overview(
        session,
        year_from=year_from,
        year_to=year_to,
        program_id=program_id,
        supervisor_limit=supervisor_limit,
    )
