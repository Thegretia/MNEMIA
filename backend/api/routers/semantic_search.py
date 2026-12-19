from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from backend.api.dependencies import CurrentUser, require_roles
from backend.core.config import Settings, get_settings
from backend.db.models.audit import AuditLog
from backend.db.models.catalog import Memory
from backend.db.models.identity import User
from backend.db.session import get_db
from backend.schemas.semantic_search import (
    IndexingReportRead,
    IndexStatusRead,
    SemanticSearchRequest,
    SemanticSearchResponse,
)
from backend.services.embeddings import EmbeddingError, EmbeddingProvider, get_embedding_provider
from backend.services.passage_indexing import (
    SourceDocumentError,
    get_index_status,
    index_memory_from_pdf,
    purge_passages,
)
from backend.services.passages import PassageNotAllowed
from backend.services.semantic_search import search_passages

router = APIRouter(prefix="/search/semantic", tags=["Recherche sémantique"])
StaffUser = Annotated[User, Depends(require_roles("admin_staff"))]


def embedding_provider() -> EmbeddingProvider:
    try:
        return get_embedding_provider()
    except EmbeddingError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Le modèle d'embedding est indisponible.",
        ) from exc


Provider = Annotated[EmbeddingProvider, Depends(embedding_provider)]


def _get_memory(session: Session, memory_id: UUID) -> Memory:
    memory = session.get(Memory, memory_id)
    if memory is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fiche introuvable.")
    return memory


def _audit(session: Session, user: User, action: str, memory: Memory, details: dict) -> None:
    session.add(
        AuditLog(
            actor_id=user.id,
            action=action,
            target_type="memory",
            target_id=str(memory.id),
            outcome="success",
            details=details,
        )
    )


@router.get(
    "",
    response_model=SemanticSearchResponse,
    summary="Rechercher des passages par le sens",
    description=(
        "Renvoie les passages les plus proches de la question, avec leur numéro de page. "
        "Seuls les mémoires approuvés et publiés sont cherchés; les mémoires confidentiels "
        "ou sous embargo ne sont renvoyés qu'aux personnes autorisées."
    ),
)
def semantic_search(
    request: Annotated[SemanticSearchRequest, Query()],
    user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    provider: Provider,
) -> SemanticSearchResponse:
    try:
        return search_passages(session, user, request, provider)
    except EmbeddingError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="La recherche sémantique est momentanément indisponible.",
        ) from exc


@router.get(
    "/index/{memory_id}",
    response_model=IndexStatusRead,
    summary="État de l'indexation d'un mémoire (personnel)",
)
def index_status(
    memory_id: UUID,
    _: StaffUser,
    session: Annotated[Session, Depends(get_db)],
    provider: Provider,
) -> IndexStatusRead:
    memory = _get_memory(session, memory_id)
    return IndexStatusRead.model_validate(get_index_status(session, memory, provider), from_attributes=True)


@router.post(
    "/index/{memory_id}",
    response_model=IndexingReportRead,
    summary="(Ré)indexer un mémoire à partir de son PDF (personnel)",
    description=(
        "Extrait le texte du PDF, le découpe en passages par page et calcule les embeddings. "
        "Refusé (409) si le mémoire n'est pas approuvé et publié."
    ),
)
def reindex_memory(
    memory_id: UUID,
    user: StaffUser,
    session: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    provider: Provider,
) -> IndexingReportRead:
    memory = _get_memory(session, memory_id)
    try:
        report = index_memory_from_pdf(session, memory, provider, settings)
    except PassageNotAllowed as exc:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except SourceDocumentError as exc:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except EmbeddingError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Le modèle d'embedding est indisponible.",
        ) from exc
    _audit(
        session,
        user,
        "passages.reindex",
        memory,
        {"passages": report.passages, "embedded": report.embedded, "model": report.model_name},
    )
    session.commit()
    return IndexingReportRead(memory_id=memory.id, **report.__dict__)


@router.delete(
    "/index/{memory_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer un mémoire de l'index sémantique (personnel)",
)
def purge_memory_index(
    memory_id: UUID,
    user: StaffUser,
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    memory = _get_memory(session, memory_id)
    removed = purge_passages(session, memory)
    _audit(session, user, "passages.purge", memory, {"passages_removed": removed})
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
