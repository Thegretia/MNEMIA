from __future__ import annotations

import logging
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

from pypdf import PdfReader
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.core.config import Settings
from backend.db.models.audit import AuditLog
from backend.db.models.catalog import IndexedPassage, Memory, PassageEmbedding
from backend.db.models.identity import User
from backend.db.models.ingestion import DocumentSource, ExtractionResult, ProcessingJob
from backend.domain.enums import DocumentKind, DocumentStatus
from backend.schemas.memory_document import MemoryPdfRead
from backend.services.memory_access import get_memory
from backend.storage.private import (
    delete_private_file,
    restore_private_file,
    save_private_file,
    stage_private_file,
)

logger = logging.getLogger(__name__)
MAX_MEMORY_PDF_BYTES = 50 * 1024 * 1024
MAX_MEMORY_PDF_PAGES = 2000


class MemoryPdfError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class MemoryPdfNotFound(Exception):
    pass


def validate_pdf(
    filename: str | None, content: bytes, max_bytes: int = MAX_MEMORY_PDF_BYTES
) -> tuple[str, str]:
    if not content:
        raise MemoryPdfError(422, "Le PDF est vide.")
    if len(content) > max_bytes:
        raise MemoryPdfError(413, f"Le PDF dépasse la limite de {max_bytes // (1024 * 1024)} Mio.")
    if b"%PDF-" not in content[:1024]:
        raise MemoryPdfError(415, "Le fichier transmis n’a pas une signature PDF valide.")
    try:
        reader = PdfReader(BytesIO(content), strict=False)
        if reader.is_encrypted:
            raise MemoryPdfError(422, "Le PDF est chiffré et ne peut pas être stocké.")
        page_count = len(reader.pages)
        if page_count == 0:
            raise MemoryPdfError(422, "Le PDF ne contient aucune page.")
        if page_count > MAX_MEMORY_PDF_PAGES:
            raise MemoryPdfError(422, "Le PDF dépasse la limite de 2 000 pages.")
    except MemoryPdfError:
        raise
    except Exception as error:
        raise MemoryPdfError(422, "Le fichier transmis n’est pas un PDF lisible.") from error

    raw_name = (filename or "memoire.pdf").replace("\\", "/").rsplit("/", 1)[-1]
    safe_name = "".join(char for char in raw_name if char.isprintable()).strip()[:255]
    if not safe_name:
        safe_name = "memoire.pdf"
    if Path(safe_name).suffix.casefold() != ".pdf":
        safe_name = f"{Path(safe_name).stem or 'memoire'}.pdf"[:255]
    return safe_name, sha256(content).hexdigest()


def _existing_documents(session: Session, memory_id: UUID) -> list[DocumentSource]:
    return list(
        session.scalars(
            select(DocumentSource)
            .where(
                DocumentSource.memory_id == memory_id,
                DocumentSource.kind == DocumentKind.MEMORY_PDF,
            )
            .with_for_update()
        ).all()
    )


def _remove_document_rows(session: Session, document_ids: list[UUID]) -> None:
    if not document_ids:
        return
    passage_ids = select(IndexedPassage.id).where(
        IndexedPassage.document_id.in_(document_ids)
    )
    session.execute(
        delete(PassageEmbedding).where(PassageEmbedding.passage_id.in_(passage_ids))
    )
    session.execute(delete(IndexedPassage).where(IndexedPassage.document_id.in_(document_ids)))
    session.execute(
        delete(ExtractionResult).where(ExtractionResult.document_id.in_(document_ids))
    )
    session.execute(delete(ProcessingJob).where(ProcessingJob.document_id.in_(document_ids)))
    session.execute(delete(DocumentSource).where(DocumentSource.id.in_(document_ids)))


def _stage_old_files(settings: Settings, documents: list[DocumentSource]) -> list[tuple[str, str]]:
    staged: list[tuple[str, str]] = []
    try:
        for document in documents:
            staged_key = stage_private_file(
                settings.storage_root, document.storage_key, settings
            )
            if staged_key is not None:
                staged.append((staged_key, document.storage_key))
    except Exception:
        for staged_key, original_key in reversed(staged):
            restore_private_file(settings.storage_root, staged_key, original_key, settings)
        raise
    return staged


def _restore_staged_files(settings: Settings, staged: list[tuple[str, str]]) -> None:
    for staged_key, original_key in reversed(staged):
        restore_private_file(settings.storage_root, staged_key, original_key, settings)


def _purge_staged_files(settings: Settings, staged: list[tuple[str, str]]) -> None:
    for staged_key, _ in staged:
        try:
            delete_private_file(settings.storage_root, staged_key, settings)
        except OSError:
            logger.exception("Impossible de purger un ancien fichier PDF privé.")


def _audit(
    session: Session, user: User, memory: Memory, action: str, details: dict[str, object]
) -> None:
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


def replace_memory_pdf(
    session: Session,
    user: User,
    memory_id: UUID,
    filename: str | None,
    content: bytes,
    settings: Settings,
) -> MemoryPdfRead:
    memory = get_memory(session, memory_id, lock=True)
    safe_name, digest = validate_pdf(filename, content, settings.max_upload_bytes)
    old_documents = _existing_documents(session, memory.id)
    old_ids = [document.id for document in old_documents]
    staged: list[tuple[str, str]] = []
    storage_key = f"memories/{memory.id}/{uuid4().hex}.pdf"
    saved_new_file = False

    try:
        save_private_file(settings.storage_root, storage_key, content, settings)
        saved_new_file = True
        staged = _stage_old_files(settings, old_documents)
        document = DocumentSource(
            memory_id=memory.id,
            uploaded_by_id=user.id,
            original_filename=safe_name,
            media_type="application/pdf",
            kind=DocumentKind.MEMORY_PDF,
            status=DocumentStatus.RECEIVED,
            size_bytes=len(content),
            sha256=digest,
            storage_key=storage_key,
        )
        session.add(document)
        _remove_document_rows(session, old_ids)
        _audit(
            session,
            user,
            memory,
            "memory.pdf_replace",
            {"removed_documents": len(old_ids), "size_bytes": len(content)},
        )
        session.commit()
        session.refresh(document)
    except Exception:
        session.rollback()
        if saved_new_file:
            try:
                delete_private_file(settings.storage_root, storage_key, settings)
            except OSError:
                logger.exception("Impossible de retirer le PDF privé après un échec de remplacement.")
        _restore_staged_files(settings, staged)
        raise

    _purge_staged_files(settings, staged)
    return MemoryPdfRead(
        id=document.id,
        memory_id=memory.id,
        filename=document.original_filename,
        media_type=document.media_type,
        size_bytes=document.size_bytes,
        status=document.status,
        created_at=document.created_at,
    )


def delete_memory_pdfs(
    session: Session,
    user: User,
    memory_id: UUID,
    settings: Settings,
) -> int:
    memory = get_memory(session, memory_id, lock=True)
    documents = _existing_documents(session, memory.id)
    if not documents:
        raise MemoryPdfNotFound
    document_ids = [document.id for document in documents]
    staged = _stage_old_files(settings, documents)
    try:
        _remove_document_rows(session, document_ids)
        _audit(
            session,
            user,
            memory,
            "memory.pdf_delete",
            {"removed_documents": len(document_ids)},
        )
        session.commit()
    except Exception:
        session.rollback()
        _restore_staged_files(settings, staged)
        raise

    _purge_staged_files(settings, staged)
    return len(document_ids)
