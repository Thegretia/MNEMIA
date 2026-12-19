"""Routes du stockage privé : consultation sécurisée, dépôt, remplacement et références.

Chaque route qui touche un fichier vérifie l'identité (cookie de session) puis les
droits côté serveur ; masquer un bouton dans l'interface ne suffit jamais.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Body, Depends, File, Form, Header, Query, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.api.dependencies import CurrentUser, get_storage, require_roles
from backend.api.file_responses import private_file_response
from backend.api.routers.memories import get_today
from backend.core.config import Settings, get_settings
from backend.db.models.identity import User
from backend.db.models.ingestion import DocumentSource
from backend.db.session import get_db
from backend.domain.enums import DocumentKind
from backend.schemas.documents import (
    DocumentRead,
    DocumentUploadResult,
    LinkDocumentRequest,
    StorageCheckReport,
)
from backend.services import documents as service
from backend.storage import PrivateStorage


router = APIRouter(tags=["Documents (stockage privé)"])

DbSession = Annotated[Session, Depends(get_db)]
Storage = Annotated[PrivateStorage, Depends(get_storage)]
AppSettings = Annotated[Settings, Depends(get_settings)]
# administrator et super_admin héritent de admin_staff.
StaffUser = Annotated[User, Depends(require_roles("admin_staff"))]
AdministratorUser = Annotated[User, Depends(require_roles("administrator"))]
RequestId = Annotated[str | None, Header(alias="X-Request-ID", include_in_schema=False)]
RangeHeader = Annotated[str | None, Header(alias="Range", include_in_schema=False)]

# Limite du corps HTTP des dépôts, appliquée pendant la lecture de la requête, AVANT
# l'analyse multipart : un envoi trop gros est coupé (413) sans être écrit en fichier
# temporaire. 50 Mo (plafond de la base, ck_document_sources_file_size_limit) + 1 Mo
# pour l'enveloppe multipart et les champs du formulaire.
MAX_UPLOAD_BODY_BYTES = 50 * 1024 * 1024 + 1024 * 1024


class ArchiveRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


def to_read(document: DocumentSource, current_id: UUID | None = None) -> DocumentRead:
    read = DocumentRead.model_validate(document)
    read.is_current = current_id is not None and document.id == current_id
    return read


def _current_id(session: Session, document: DocumentSource) -> UUID | None:
    if document.memory_id is None or document.kind != DocumentKind.MEMORY_PDF:
        return None
    current = service.current_memory_pdf(session, document.memory_id)
    return current.id if current else None


# ------------------------------------------------------------- consultation (tous)
@router.get(
    "/memoires/{memory_id}/pdf",
    summary="Lire le PDF d’un mémoire (flux contrôlé)",
    response_class=Response,
    responses={
        200: {"content": {"application/pdf": {}}, "description": "PDF complet."},
        206: {"description": "Plage d’octets demandée via l’en-tête Range (PDF.js)."},
        403: {"description": "Mémoire confidentiel ou sous embargo."},
        404: {"description": "Mémoire inexistant, non publié ou sans PDF."},
    },
)
def read_memory_pdf(
    memory_id: UUID,
    user: CurrentUser,
    session: DbSession,
    storage: Storage,
    today: Annotated[date, Depends(get_today)],
    download: Annotated[bool, Query(description="Proposer le téléchargement au lieu de l’affichage.")] = False,
    range_header: RangeHeader = None,
    request_id: RequestId = None,
) -> Response:
    ctx = service.RequestContext(actor=user, request_id=request_id)
    document = service.authorize_memory_pdf(session, ctx, memory_id, today=today)
    service.ensure_integrity(session, storage, ctx, document)
    return private_file_response(storage, document, range_header=range_header, download=download)


# ------------------------------------------------------- gestion (personnel habilité)
@router.post(
    "/admin/documents",
    response_model=DocumentUploadResult,
    status_code=status.HTTP_201_CREATED,
    max_body_size=MAX_UPLOAD_BODY_BYTES,
    summary="Déposer un PDF ou une page de garde dans le stockage privé",
)
def upload_document(
    user: StaffUser,
    session: DbSession,
    storage: Storage,
    settings: AppSettings,
    file: Annotated[UploadFile, File(description="PDF, JPG ou PNG ; 50 Mo maximum.")],
    kind: Annotated[Literal["memory_pdf", "cover_image"], Form()] = "memory_pdf",
    memory_id: Annotated[UUID | None, Form(description="Fiche mémoire à laquelle rattacher le fichier.")] = None,
    request_id: RequestId = None,
) -> DocumentUploadResult:
    ctx = service.RequestContext(actor=user, request_id=request_id)
    document, duplicates = service.upload_document(
        session, storage, settings, ctx,
        stream=file.file, filename=file.filename, kind=DocumentKind(kind), memory_id=memory_id,
    )
    return DocumentUploadResult(
        document=to_read(document, _current_id(session, document)),
        probable_duplicates=duplicates,
    )


@router.get(
    "/admin/documents/{document_id}",
    response_model=DocumentRead,
    summary="Consulter les métadonnées et la référence d’un document",
)
def read_document_metadata(document_id: UUID, _: StaffUser, session: DbSession) -> DocumentRead:
    document = service.get_document(session, document_id)
    return to_read(document, _current_id(session, document))


@router.get(
    "/admin/documents/{document_id}/content",
    summary="Lire un document quelle que soit sa publication (revue de fiche)",
    response_class=Response,
)
def read_document_content(
    document_id: UUID,
    user: StaffUser,
    session: DbSession,
    storage: Storage,
    download: bool = False,
    range_header: RangeHeader = None,
    request_id: RequestId = None,
) -> Response:
    ctx = service.RequestContext(actor=user, request_id=request_id)
    # Le personnel peut relire tout document (revue), mais la lecture d'un document
    # confidentiel, sous embargo ou non publié est tracée, comme sur la route publique.
    document = service.authorize_document_content(session, ctx, document_id)
    service.ensure_integrity(session, storage, ctx, document)
    return private_file_response(storage, document, range_header=range_header, download=download)


@router.get(
    "/admin/memories/{memory_id}/documents",
    response_model=list[DocumentRead],
    summary="Historique des fichiers d’un mémoire (versions et pages de garde)",
)
def list_memory_documents(memory_id: UUID, _: StaffUser, session: DbSession) -> list[DocumentRead]:
    current = service.current_memory_pdf(session, memory_id)
    current_id = current.id if current else None
    return [to_read(d, current_id) for d in service.list_memory_documents(session, memory_id)]


@router.put(
    "/admin/memories/{memory_id}/pdf",
    response_model=DocumentRead,
    max_body_size=MAX_UPLOAD_BODY_BYTES,
    summary="Remplacer le PDF d’un mémoire (l’ancienne version est archivée, pas supprimée)",
)
def replace_memory_pdf(
    memory_id: UUID,
    user: StaffUser,
    session: DbSession,
    storage: Storage,
    settings: AppSettings,
    file: Annotated[UploadFile, File(description="Nouveau PDF ; 50 Mo maximum.")],
    reason: Annotated[str | None, Form(max_length=500)] = None,
    request_id: RequestId = None,
) -> DocumentRead:
    ctx = service.RequestContext(actor=user, request_id=request_id)
    document, _previous = service.replace_memory_pdf(
        session, storage, settings, ctx,
        memory_id=memory_id, stream=file.file, filename=file.filename, reason=reason,
    )
    return to_read(document, document.id)


@router.put(
    "/admin/documents/{document_id}/memory",
    response_model=DocumentRead,
    summary="Rattacher un document stocké à une fiche mémoire",
)
def link_document(
    document_id: UUID, payload: LinkDocumentRequest, user: StaffUser, session: DbSession,
    request_id: RequestId = None,
) -> DocumentRead:
    ctx = service.RequestContext(actor=user, request_id=request_id)
    document = service.link_document_to_memory(
        session, ctx, document_id=document_id, memory_id=payload.memory_id
    )
    return to_read(document, _current_id(session, document))


@router.post(
    "/admin/documents/{document_id}/archive",
    response_model=DocumentRead,
    summary="Archiver un document (logique et réversible)",
)
def archive_document(
    document_id: UUID,
    user: StaffUser,
    session: DbSession,
    payload: Annotated[ArchiveRequest | None, Body()] = None,
    request_id: RequestId = None,
) -> DocumentRead:
    ctx = service.RequestContext(actor=user, request_id=request_id)
    document = service.archive_document(
        session, ctx, document_id=document_id, reason=payload.reason if payload else None
    )
    return to_read(document, _current_id(session, document))


# ------------------------------------------------------------- administrateur seul
@router.post(
    "/admin/documents/{document_id}/restore",
    response_model=DocumentRead,
    summary="Restaurer un document archivé (administrateur)",
)
def restore_document(
    document_id: UUID,
    user: AdministratorUser,
    session: DbSession,
    storage: Storage,
    request_id: RequestId = None,
) -> DocumentRead:
    ctx = service.RequestContext(actor=user, request_id=request_id)
    document = service.restore_document(session, storage, ctx, document_id=document_id)
    return to_read(document, _current_id(session, document))


@router.get(
    "/admin/storage/check",
    response_model=StorageCheckReport,
    summary="Contrôler la cohérence base ↔ stockage (fichiers manquants, altérés, orphelins)",
)
def check_storage(
    _: AdministratorUser,
    session: DbSession,
    storage: Storage,
    verify_hashes: Annotated[
        bool, Query(description="Recalculer le SHA-256 de chaque fichier (plus lent).")
    ] = False,
) -> StorageCheckReport:
    return StorageCheckReport(
        **service.check_storage_references(session, storage, verify_hashes=verify_hashes)
    )
