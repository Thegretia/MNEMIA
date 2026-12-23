"""Memory-scoped chatbot endpoints and staff-only document indexing."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.dependencies import CurrentUser, require_roles
from backend.api.rate_limits import per_user_rate_limit
from backend.core.config import Settings, get_settings
from backend.db.models.identity import User
from backend.db.models.ingestion import DocumentSource
from backend.db.session import get_db
from backend.domain.enums import DocumentKind, DocumentStatus
from backend.schemas.chatbot import (
    ChatAnswer,
    ChatAsk,
    ChatHistory,
    ChatMessageRead,
    ChatSessionSummary,
    IndexPagesRequest,
    IndexResult,
    RatingRead,
    RatingUpdate,
)
from backend.services.chatbot import rag
from backend.services.chatbot.errors import (
    ChatConfigurationError,
    ChatProviderError,
    NoUsablePageText,
    PdfLibraryUnavailable,
    PdfTextExtractionError,
)

router = APIRouter(tags=["Assistant de mémoire (RAG)"])
StaffUser = Annotated[
    User,
    Depends(require_roles("admin_staff", "administrator", "super_admin")),
]
DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def _map_chat_error(error: Exception) -> HTTPException:
    if isinstance(error, rag.ChatNotFound):
        return HTTPException(status_code=404, detail="Mémoire ou conversation introuvable.")
    if isinstance(error, rag.ChatConflict):
        return HTTPException(status_code=409, detail=str(error) or "Opération incompatible avec l’état du document.")
    if isinstance(error, rag.ChatNotIndexed):
        return HTTPException(status_code=409, detail="Ce mémoire n’est pas encore indexé avec le modèle d’embedding configuré.")
    if isinstance(error, rag.ChatExternalProviderForbidden):
        return HTTPException(
            status_code=403,
            detail=(
                "L’assistant est désactivé pour ce mémoire confidentiel ou sous embargo : "
                "son contenu ne doit pas être envoyé à un service IA externe."
            ),
        )
    if isinstance(error, rag.ChatQuestionTooLong):
        return HTTPException(
            status_code=422,
            detail="La question dépasse la longueur sûre du modèle d’embedding. Reformule-la plus brièvement.",
        )
    if isinstance(error, ChatConfigurationError):
        return HTTPException(status_code=503, detail="Le fournisseur configuré pour le chatbot n’est pas prêt.")
    if isinstance(error, ChatProviderError):
        if error.status_code in {401, 403}:
            return HTTPException(status_code=503, detail="Le fournisseur IA a refusé la clé ou l’accès au modèle configuré.")
        if error.status_code == 402:
            return HTTPException(status_code=503, detail="Le compte du fournisseur IA ne permet pas cet appel. Vérifie son accès gratuit et ses limites de facturation.")
        if error.status_code == 429:
            if error.rate_limit_remaining == "0":
                detail = "Le quota de requêtes OpenRouter est épuisé pour le moment; attends sa réinitialisation."
            else:
                detail = "Le modèle ou son fournisseur limite temporairement les requêtes; réessaie après le délai indiqué."
            headers = {}
            if error.retry_after:
                headers["Retry-After"] = error.retry_after
            if error.rate_limit_limit:
                headers["X-RateLimit-Limit"] = error.rate_limit_limit
            if error.rate_limit_remaining:
                headers["X-RateLimit-Remaining"] = error.rate_limit_remaining
            if error.rate_limit_reset:
                headers["X-RateLimit-Reset"] = error.rate_limit_reset
            return HTTPException(status_code=503, detail=detail, headers=headers or None)
        if error.status_code == 404:
            return HTTPException(
                status_code=503,
                detail="Le modèle est indisponible ou aucun endpoint ne satisfait la politique de routage configurée.",
            )
        return HTTPException(status_code=502, detail=str(error))
    if isinstance(error, PdfLibraryUnavailable):
        return HTTPException(status_code=503, detail="Le lecteur PDF n’est pas installé. Exécute pip install -r backend/requirements.txt.")
    if isinstance(error, PdfTextExtractionError):
        return HTTPException(status_code=422, detail=str(error))
    if isinstance(error, NoUsablePageText):
        return HTTPException(status_code=422, detail="Aucun texte exploitable. Le texte OCR doit être envoyé via l’endpoint /index-pages.")
    return HTTPException(status_code=500, detail="Le traitement du chatbot a échoué.")


@router.post(
    "/staff/memories/{memory_id}/chat/index-pdf",
    response_model=IndexResult,
    summary="Stocker en privé et indexer le PDF d’un mémoire",
    description=(
        "Réservé au personnel. Extrait le texte des PDF numériques, le découpe en passages, "
        "calcule les embeddings avec FastEmbed local par défaut et les conserve dans PostgreSQL/pgvector. Un PDF "
        "scanné reste privé et renvoie `ocr_required`; son texte pourra ensuite être envoyé "
        "avec `/index-pages`. Limite : 50 Mio."
    ),
    dependencies=[per_user_rate_limit("index", "index_rate_limit_per_user", "index_rate_window_seconds")],
    responses={401: {"description": "Authentification requise."}, 403: {"description": "Rôle personnel requis."}, 429: {"description": "Trop d’indexations : réessaie plus tard."}},
)
def index_pdf(
    memory_id: UUID,
    user: StaffUser,
    session: DbSession,
    settings: AppSettings,
    file: Annotated[UploadFile, File(description="PDF du mémoire (50 Mio maximum).")],
) -> IndexResult:
    try:
        memory = rag.accessible_memory(session, user, memory_id)
        limit = settings.max_upload_bytes
        content = file.file.read(limit + 1)
        if not content:
            raise HTTPException(status_code=422, detail="Le PDF est vide.")
        if len(content) > limit:
            raise HTTPException(status_code=413, detail=f"Le PDF dépasse la limite de {limit // (1024 * 1024)} Mio.")
        if b"%PDF-" not in content[:1024]:
            raise HTTPException(status_code=415, detail="Le fichier transmis n’a pas une signature PDF valide.")
        return rag.index_pdf(
            session,
            user,
            memory,
            file.filename or "memoire.pdf",
            content,
            settings,
        )
    except (
        rag.ChatNotFound,
        rag.ChatConflict,
        rag.ChatExternalProviderForbidden,
        ChatConfigurationError,
        ChatProviderError,
        PdfLibraryUnavailable,
        PdfTextExtractionError,
    ) as error:
        raise _map_chat_error(error) from error


@router.post(
    "/staff/memories/{memory_id}/chat/index-pages",
    response_model=IndexResult,
    summary="Indexer le texte OCR page par page (contrat axe 1)",
    description=(
        "Réservé au personnel. Reçoit le texte OCR normalisé de l’axe 1, garde les numéros "
        "de page, crée les passages et embeddings, puis enregistre les versions de modèles. "
        "Le PDF correspondant doit d’abord être enregistré via `/index-pdf`."
    ),
    dependencies=[per_user_rate_limit("index", "index_rate_limit_per_user", "index_rate_window_seconds")],
)
def index_ocr_pages(
    memory_id: UUID,
    user: StaffUser,
    session: DbSession,
    settings: AppSettings,
    payload: IndexPagesRequest,
) -> IndexResult:
    try:
        memory = rag.accessible_memory(session, user, memory_id)
        document = session.scalar(
            select(DocumentSource).where(
                DocumentSource.id == payload.document_id,
                DocumentSource.memory_id == memory.id,
                DocumentSource.kind == DocumentKind.MEMORY_PDF,
                DocumentSource.status.in_([DocumentStatus.RECEIVED, DocumentStatus.READY]),
            )
        )
        if document is None:
            raise rag.ChatNotFound
        result = rag.index_page_texts(
            session,
            user,
            memory,
            document,
            payload.pages,
            settings,
            model_versions=payload.model_versions,
        )
        return result
    except (
        rag.ChatNotFound,
        rag.ChatConflict,
        rag.ChatExternalProviderForbidden,
        ChatConfigurationError,
        ChatProviderError,
        NoUsablePageText,
    ) as error:
        raise _map_chat_error(error) from error


@router.post(
    "/memoires/{memory_id}/chat/messages",
    response_model=ChatAnswer,
    summary="Poser une question sur le mémoire ouvert",
    description=(
        "Recherche des passages dans le seul mémoire indiqué, vérifie les droits de lecture, "
        "puis demande une réponse au fournisseur IA configuré. Si `session_id` est absent, une conversation est créée. "
        "Pour continuer, renvoie le `session_id` exact de la réponse précédente. Les relances courtes comme "
        "« vas-y » réutilisent alors le sujet précédent pour retrouver les passages."
    ),
    dependencies=[per_user_rate_limit("chat", "chat_rate_limit_per_user", "chat_rate_window_seconds")],
    responses={
        404: {"description": "Mémoire ou conversation introuvable."},
        403: {"description": "Mémoire confidentiel ou sous embargo : fournisseur IA externe refusé."},
        409: {"description": "Mémoire pas encore indexé pour l’embedding configuré."},
        429: {"description": "Trop de questions : réessaie plus tard."},
        422: {"description": "Question invalide ou trop longue pour l’embedding."},
        502: {"description": "Le fournisseur IA n’a pas fourni de réponse finale exploitable."},
        503: {"description": "Modèle indisponible, limitation temporaire ou accès IA refusé."},
    },
)
def ask_question(
    memory_id: UUID,
    payload: ChatAsk,
    user: CurrentUser,
    session: DbSession,
    settings: AppSettings,
) -> ChatAnswer:
    try:
        memory = rag.accessible_memory(session, user, memory_id)
        chat_session, message, sources, model = rag.ask_memory(
            session,
            user,
            memory,
            payload.question,
            payload.session_id,
            settings,
        )
        return ChatAnswer(
            session_id=chat_session.id,
            message_id=message.id,
            answer=message.content,
            sources=sources,
            model=model,
            created_at=message.created_at,
        )
    except (
        rag.ChatNotFound,
        rag.ChatExternalProviderForbidden,
        rag.ChatNotIndexed,
        rag.ChatQuestionTooLong,
        ChatConfigurationError,
        ChatProviderError,
    ) as error:
        raise _map_chat_error(error) from error


@router.get(
    "/memoires/{memory_id}/chat/sessions",
    response_model=list[ChatSessionSummary],
    summary="Lister mes conversations sur ce mémoire",
)
def get_sessions(memory_id: UUID, user: CurrentUser, session: DbSession):
    try:
        rag.accessible_memory(session, user, memory_id)
        return rag.list_sessions(session, user, memory_id)
    except rag.ChatNotFound as error:
        raise _map_chat_error(error) from error


@router.get(
    "/memoires/{memory_id}/chat/sessions/{session_id}",
    response_model=ChatHistory,
    summary="Consulter l’historique d’une conversation",
)
def get_session_history(
    memory_id: UUID,
    session_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> ChatHistory:
    try:
        rag.accessible_memory(session, user, memory_id)
        chat_session, messages = rag.read_session(session, user, memory_id, session_id)
        return ChatHistory(
            session_id=chat_session.id,
            memory_id=chat_session.memory_id,
            title=chat_session.title,
            messages=[ChatMessageRead.model_validate(message, from_attributes=True) for message in messages],
        )
    except rag.ChatNotFound as error:
        raise _map_chat_error(error) from error


@router.patch(
    "/memoires/{memory_id}/chat/messages/{message_id}/rating",
    response_model=RatingRead,
    summary="Évaluer une réponse du chatbot",
)
def rate_message(
    memory_id: UUID,
    message_id: UUID,
    payload: RatingUpdate,
    user: CurrentUser,
    session: DbSession,
) -> RatingRead:
    try:
        rag.accessible_memory(session, user, memory_id)
        message = rag.rate_answer(session, user, memory_id, message_id, payload.rating)
        return RatingRead(message_id=message.id, rating=message.rating or payload.rating)
    except rag.ChatNotFound as error:
        raise _map_chat_error(error) from error
