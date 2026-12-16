"""Routes de lecture du catalogue : recherche et listes de référence.

Routeur court : les règles vivent dans ``services/search``. Erreurs au format
``{"detail": {"code", "message"}}`` attendu par le client.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.api.dependencies import CurrentUser
from backend.db.models.audit import AuditLog
from backend.db.session import get_db
from backend.schemas.search import (
    ReferencesResponse,
    SearchResponse,
    references_response,
    search_response,
)
from backend.services.search.errors import ForbiddenFilter, SearchError
from backend.services.search.params import SearchRequest
from backend.services.search.service import get_references, search_memories
from backend.services.search.visibility import local_today

router = APIRouter(tags=["Catalogue"])

ERROR_RESPONSES = {
    401: {"description": "Authentification requise."},
    403: {"description": "`forbidden_filter` : filtre réservé au personnel administratif."},
    422: {"description": "`bad_filter` ou `bad_query` : paramètre invalide."},
}


def get_today() -> date:
    """Today in Cameroon; a dependency so tests can fix the date."""
    return local_today()


def _http_error(error: SearchError) -> HTTPException:
    return HTTPException(
        status_code=error.status_code,
        detail={"code": error.code, "message": error.message},
    )


def _audit_denied_filters(session: Session, user_id, error: ForbiddenFilter) -> None:
    # On ne journalise ni la phrase saisie ni les valeurs : seulement les noms de filtres refusés.
    session.add(
        AuditLog(
            actor_id=user_id,
            action="search.filter_denied",
            target_type="memories",
            outcome="denied",
            details={"filters": list(error.filters)},
        )
    )
    session.commit()


@router.get(
    "/memoires",
    response_model=SearchResponse,
    response_model_exclude_unset=True,
    responses=ERROR_RESPONSES,
    summary="Rechercher des mémoires",
    description=(
        "Phrase libre (`q`) et/ou filtres combinables. Seules les fiches que l'appelant est "
        "autorisé à consulter sont comptées et renvoyées. Un paramètre explicite remplace le "
        "critère de même famille détecté dans `q`. `statut` et `acces` sont réservés au personnel."
    ),
)
def list_memories(
    user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    today: Annotated[date, Depends(get_today)],
    q: Annotated[str | None, Query(description="Phrase libre, 200 caractères au plus.")] = None,
    theme: Annotated[str | None, Query(description="Mots du thème.")] = None,
    auteur: Annotated[str | None, Query(description="Nom d'un auteur.")] = None,
    encadrant: Annotated[str | None, Query(description="Nom d'un encadrant.")] = None,
    annee: Annotated[str | None, Query(description="Année, 1990 à l'année suivante.")] = None,
    filiere: Annotated[str | None, Query(description="Code de filière (casse ignorée).")] = None,
    statut: Annotated[
        str | None, Query(description="Personnel : a_verifier, publie, depublie, archive.")
    ] = None,
    acces: Annotated[
        str | None, Query(description="Personnel : normal, confidentiel, embargo.")
    ] = None,
    page: Annotated[str | None, Query(description="Page, à partir de 1.")] = None,
    page_size: Annotated[str | None, Query(description="Taille de page, 1 à 100 (20).")] = None,
) -> SearchResponse:
    request = SearchRequest(
        q=q, theme=theme, auteur=auteur, encadrant=encadrant, annee=annee, filiere=filiere,
        statut=statut, acces=acces, page=page, page_size=page_size,
    )
    try:
        result = search_memories(session, user, request, today)
    except ForbiddenFilter as error:
        _audit_denied_filters(session, user.id, error)
        raise _http_error(error) from error
    except SearchError as error:
        raise _http_error(error) from error
    return search_response(result)


@router.get(
    "/references",
    response_model=ReferencesResponse,
    responses={401: ERROR_RESPONSES[401]},
    summary="Filières actives et années disponibles",
    description="Les années proviennent uniquement des fiches visibles par l'appelant.",
)
def list_references(
    user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    today: Annotated[date, Depends(get_today)],
) -> ReferencesResponse:
    return references_response(get_references(session, user, today))
