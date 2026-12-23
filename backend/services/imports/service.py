"""Durable import workflow. OCR and metadata extraction are intentionally not run here."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import os
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from tempfile import gettempdir
from typing import BinaryIO
from uuid import UUID, uuid4

from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from backend.core.config import Settings
from backend.db.models.audit import AuditLog, Notification
from backend.db.models.catalog import Memory, MemoryParticipant
from backend.db.models.identity import User
from backend.db.models.ingestion import DocumentSource, ImportBatch, ProcessingJob
from backend.db.repositories.memories import create_memory
from backend.db.session import get_session_factory
from backend.domain.enums import (
    BatchStatus,
    DocumentKind,
    DocumentStatus,
    JobStatus,
    JobType,
)
from backend.storage.private import (
    delete_private_file,
    private_file_path,
    read_private_file,
    save_private_file_from_path,
)
from backend.services.notifications import add_notification

PDF_SIGNATURE = b"%PDF-"
PDF_MEDIA_TYPES = {"", "application/pdf", "application/octet-stream"}
TERMINAL_JOB_STATUSES = {
    JobStatus.SUCCEEDED,
    JobStatus.FAILED,
    JobStatus.NOT_RECOGNIZED,
    JobStatus.CANCELLED,
}


class ImportConflict(Exception):
    """An idempotency key was reused for a different payload or owner."""


class ImportNotFound(Exception):
    pass


class ImportRetryDenied(Exception):
    pass


class InvalidPdf(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class StagedPdf:
    original_filename: str
    media_type: str
    storage_key: str
    size_bytes: int
    sha256: str
    stored: bool
    error_code: str | None = None
    error_message: str | None = None


def _safe_filename(filename: str | None) -> str:
    name = (filename or "document-sans-nom").replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(char for char in name if char.isprintable()).strip()[:255]
    return name or "document-sans-nom"


def stage_pdf_upload(
    *,
    stream: BinaryIO,
    filename: str | None,
    content_type: str | None,
    settings: Settings,
    batch_id: UUID,
    remaining_batch_bytes: int,
) -> StagedPdf:
    """Stream a candidate PDF to private storage while enforcing upload limits and signature."""
    safe_name = _safe_filename(filename)
    media_type = (content_type or "").split(";", 1)[0].strip().casefold()
    stored_media_type = media_type or "application/octet-stream"
    errors: list[tuple[str, str]] = []
    if Path(safe_name).suffix.casefold() != ".pdf":
        errors.append(("unsupported_type", "Seuls les fichiers PDF sont acceptés."))
    if media_type not in PDF_MEDIA_TYPES:
        errors.append(("unsupported_type", "Le type MIME transmis n’est pas celui d’un PDF."))

    storage_key = f"imports/{batch_id}/{uuid4().hex}.pdf"
    destination = (
        private_file_path(settings.storage_root, storage_key, settings)
        if settings.storage_backend == "filesystem"
        else None
    )
    temporary = (
        destination.with_name(f".{destination.name}.{uuid4().hex}.tmp")
        if destination is not None
        else Path(gettempdir()) / f"mnemia-{uuid4().hex}.pdf.tmp"
    )
    digest = sha256()
    signature_prefix = bytearray()
    size_bytes = 0
    total_limit_hit = False
    temp_file = None
    try:
        if destination is not None:
            destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not errors and remaining_batch_bytes > 0:
            # 0o600 dès la création : le PDF reçu n'est lisible que par le processus.
            temp_file = os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb")
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            size_bytes += len(chunk)
            if len(signature_prefix) < 1024:
                signature_prefix.extend(chunk[: 1024 - len(signature_prefix)])
            if size_bytes > settings.max_upload_bytes:
                errors.append(("file_too_large", "Le fichier dépasse la limite de 50 Mio."))
                break
            if size_bytes > remaining_batch_bytes:
                total_limit_hit = True
                errors.append(("batch_too_large", "La taille totale du lot dépasse la limite configurée."))
                break
            if temp_file is not None:
                temp_file.write(chunk)

        if size_bytes == 0:
            errors.append(("empty_file", "Le PDF est vide."))
        if not errors and PDF_SIGNATURE not in signature_prefix:
            errors.append(("invalid_signature", "La signature du fichier n’est pas celle d’un PDF."))

        if errors:
            if temp_file is not None:
                temp_file.close()
                temp_file = None
            temporary.unlink(missing_ok=True)
            if total_limit_hit and size_bytes <= settings.max_upload_bytes:
                digest.update(b"mnemia-batch-limit")
            return StagedPdf(
                original_filename=safe_name,
                media_type=stored_media_type[:120],
                storage_key=storage_key,
                size_bytes=min(size_bytes, settings.max_upload_bytes),
                sha256=digest.hexdigest(),
                stored=False,
                error_code=errors[0][0],
                error_message=errors[0][1],
            )

        assert temp_file is not None
        temp_file.flush()
        temp_file.close()
        temp_file = None
        temporary.chmod(0o600)
        if destination is not None:
            temporary.replace(destination)
        else:
            save_private_file_from_path(
                settings.storage_root, storage_key, temporary, settings
            )
            temporary.unlink(missing_ok=True)
        return StagedPdf(
            original_filename=safe_name,
            media_type="application/pdf",
            storage_key=storage_key,
            size_bytes=size_bytes,
            sha256=digest.hexdigest(),
            stored=True,
        )
    except OSError:
        if temp_file is not None:
            try:
                temp_file.close()
            except OSError:
                pass
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        return StagedPdf(
            original_filename=safe_name,
            media_type=stored_media_type[:120],
            storage_key=storage_key,
            size_bytes=min(size_bytes, settings.max_upload_bytes),
            sha256=digest.hexdigest(),
            stored=False,
            error_code="file_io_error",
            error_message="L’API n’a pas pu lire ou stocker ce fichier.",
        )
    except Exception:
        if temp_file is not None:
            temp_file.close()
        temporary.unlink(missing_ok=True)
        raise


def discard_staged_uploads(settings: Settings, files: list[StagedPdf]) -> None:
    for file in files:
        if file.stored:
            delete_private_file(settings.storage_root, file.storage_key, settings)


def _request_key(user: User, key: str) -> str:
    return sha256(f"{user.id}:{key}".encode("utf-8")).hexdigest()


def _manifest(files: list[StagedPdf]) -> list[tuple[str, str, str, int]]:
    return [
        (file.original_filename, file.media_type, file.sha256, file.size_bytes)
        for file in files
    ]


def _stored_manifest(session: Session, batch_id: UUID) -> list[tuple[str, str, str, int]]:
    rows = session.execute(
        select(
            DocumentSource.original_filename,
            DocumentSource.media_type,
            DocumentSource.sha256,
            DocumentSource.size_bytes,
        )
        .join(ProcessingJob, ProcessingJob.document_id == DocumentSource.id)
        .where(ProcessingJob.batch_id == batch_id)
        .order_by(ProcessingJob.idempotency_key)
    ).all()
    return [(name, media, digest, size) for name, media, digest, size in rows]


def _load_idempotent_batch(
    session: Session,
    *,
    user_id: UUID,
    key: str,
    files: list[StagedPdf],
) -> ImportBatch | None:
    batch = session.scalar(select(ImportBatch).where(ImportBatch.idempotency_key == key))
    if batch is None:
        return None
    if batch.created_by_id != user_id or _stored_manifest(session, batch.id) != _manifest(files):
        raise ImportConflict("Cette clé d’idempotence a déjà servi pour une autre requête.")
    return batch


def _sync_batch_status(session: Session, batch_id: UUID | None) -> None:
    if batch_id is None:
        return
    # The session factory disables autoflush. Flush job updates before reading
    # the aggregate rows, otherwise a worker can mark a job succeeded while its
    # batch remains queued/running until another request happens to update it.
    session.flush()
    batch = session.scalar(
        select(ImportBatch).where(ImportBatch.id == batch_id).with_for_update()
    )
    if batch is None:
        return
    job_rows = session.execute(
        select(ProcessingJob.status, ProcessingJob.started_at).where(
            ProcessingJob.batch_id == batch_id
        )
    ).all()
    counts = Counter(status for status, _ in job_rows)
    succeeded = counts[JobStatus.SUCCEEDED]
    failed = counts[JobStatus.FAILED] + counts[JobStatus.NOT_RECOGNIZED]
    processed = succeeded + failed + counts[JobStatus.CANCELLED]
    batch.processed_files = min(processed, batch.total_files)
    batch.succeeded_files = succeeded
    batch.failed_files = failed
    starts = [started for _, started in job_rows if started is not None]
    batch.started_at = min(starts) if starts else None

    if batch.processed_files < batch.total_files:
        batch.status = (
            BatchStatus.RUNNING
            if counts[JobStatus.RUNNING]
            else BatchStatus.QUEUED
        )
        batch.finished_at = None
    elif failed and succeeded:
        batch.status = BatchStatus.COMPLETED_WITH_ERRORS
        batch.finished_at = datetime.now(UTC)
    elif failed:
        batch.status = BatchStatus.FAILED
        batch.finished_at = datetime.now(UTC)
    else:
        batch.status = BatchStatus.COMPLETED
        batch.finished_at = datetime.now(UTC)

    if batch.status in {
        BatchStatus.COMPLETED,
        BatchStatus.COMPLETED_WITH_ERRORS,
        BatchStatus.FAILED,
    }:
        _upsert_import_notification(session, batch)


def _upsert_import_notification(session: Session, batch: ImportBatch) -> None:
    """Keep one current terminal notification per batch, including after a retry."""
    succeeded = batch.succeeded_files
    failed = batch.failed_files
    if batch.status == BatchStatus.COMPLETED:
        kind = "import_completed"
        message = (
            f"Import terminé : {succeeded} fichier(s) traité(s) avec succès. "
            "Les fiches sont prêtes à être complétées ou vérifiées."
        )
    elif batch.status == BatchStatus.COMPLETED_WITH_ERRORS:
        kind = "import_failed"
        message = (
            f"Import terminé avec des erreurs : {succeeded} fichier(s) réussi(s), "
            f"{failed} en échec. Consulte le détail du lot."
        )
    else:
        kind = "import_failed"
        message = f"L’import a échoué : {failed} fichier(s) en échec. Consulte le détail du lot."

    candidates = session.scalars(
        select(Notification)
        .where(
            Notification.user_id == batch.created_by_id,
            Notification.kind.in_(["import_completed", "import_failed"]),
        )
        .with_for_update()
    ).all()
    notification = next(
        (
            item
            for item in candidates
            if item.payload.get("batch_id") == str(batch.id)
        ),
        None,
    )
    payload = {
        "batch_id": str(batch.id),
        "status": batch.status.value,
        "total_files": batch.total_files,
        "processed_files": batch.processed_files,
        "succeeded_files": succeeded,
        "failed_files": failed,
    }
    if notification is None:
        add_notification(
            session,
            user_id=batch.created_by_id,
            kind=kind,
            message=message,
            payload=payload,
        )
    else:
        notification.kind = kind
        notification.message = message
        notification.payload = payload
        notification.read_at = None


def create_import_batch(
    session: Session,
    user: User,
    files: list[StagedPdf],
    idempotency_key: str,
    settings: Settings,
    batch_id: UUID,
) -> tuple[UUID, bool]:
    """Persist one document/job per input; return batch UUID and whether it was replayed."""
    key = _request_key(user, idempotency_key)
    try:
        existing = _load_idempotent_batch(
            session, user_id=user.id, key=key, files=files
        )
    except Exception:
        discard_staged_uploads(settings, files)
        raise
    if existing is not None:
        discard_staged_uploads(settings, files)
        return existing.id, True

    batch = ImportBatch(
        id=batch_id,
        created_by_id=user.id,
        status=BatchStatus.QUEUED,
        idempotency_key=key,
        total_files=len(files),
        processed_files=0,
        succeeded_files=0,
        failed_files=0,
    )
    session.add(batch)
    for position, staged in enumerate(files):
        document = DocumentSource(
            memory_id=None,
            uploaded_by_id=user.id,
            original_filename=staged.original_filename,
            media_type=staged.media_type,
            kind=DocumentKind.MEMORY_PDF,
            status=DocumentStatus.RECEIVED if staged.stored else DocumentStatus.REJECTED,
            size_bytes=staged.size_bytes,
            sha256=staged.sha256,
            storage_key=staged.storage_key,
            is_temporary=False,
        )
        job = ProcessingJob(
            batch_id=batch_id,
            document=document,
            requested_by_id=user.id,
            job_type=JobType.MEMORY_IMPORT,
            status=JobStatus.QUEUED if staged.stored else JobStatus.FAILED,
            progress=0 if staged.stored else 100,
            idempotency_key=f"{key}:{position:03d}",
            model_versions={"pipeline": "pdf-validation-only", "axis_1": "pending"},
            error_code=staged.error_code,
            error_message=staged.error_message,
            finished_at=None if staged.stored else datetime.now(UTC),
        )
        session.add(job)

    try:
        session.flush()
        _sync_batch_status(session, batch_id)
        session.commit()
    except IntegrityError:
        session.rollback()
        try:
            existing = _load_idempotent_batch(
                session, user_id=user.id, key=key, files=files
            )
        except Exception:
            discard_staged_uploads(settings, files)
            raise
        if existing is not None:
            discard_staged_uploads(settings, files)
            return existing.id, True
        discard_staged_uploads(settings, files)
        raise
    except Exception:
        session.rollback()
        discard_staged_uploads(settings, files)
        raise
    return batch_id, False


def load_owned_batch(session: Session, batch_id: UUID, user_id: UUID) -> ImportBatch:
    batch = session.scalar(
        select(ImportBatch)
        .where(ImportBatch.id == batch_id, ImportBatch.created_by_id == user_id)
        .options(selectinload(ImportBatch.jobs).joinedload(ProcessingJob.document))
    )
    if batch is None:
        raise ImportNotFound
    return batch


def queued_job_ids(session: Session, batch_id: UUID) -> list[UUID]:
    return list(
        session.scalars(
            select(ProcessingJob.id)
            .where(
                ProcessingJob.batch_id == batch_id,
                ProcessingJob.status == JobStatus.QUEUED,
            )
            .order_by(ProcessingJob.idempotency_key)
        ).all()
    )


def mark_queue_failure(session: Session, job_id: UUID) -> None:
    job = session.scalar(
        select(ProcessingJob).where(ProcessingJob.id == job_id).with_for_update()
    )
    if job is None or job.status != JobStatus.QUEUED:
        return
    job.status = JobStatus.FAILED
    job.progress = 100
    job.error_code = "queue_unavailable"
    job.error_message = "Le worker n’a pas pu être contacté. Relance ce fichier après vérification de Redis."
    job.finished_at = datetime.now(UTC)
    _sync_batch_status(session, job.batch_id)
    session.commit()


def retry_import_job(session: Session, job_id: UUID, user_id: UUID) -> tuple[UUID, UUID]:
    job = session.scalar(
        select(ProcessingJob)
        .join(ImportBatch, ImportBatch.id == ProcessingJob.batch_id)
        .where(ProcessingJob.id == job_id, ImportBatch.created_by_id == user_id)
        .with_for_update()
    )
    if job is None:
        raise ImportNotFound
    if job.status != JobStatus.FAILED or job.document.status != DocumentStatus.RECEIVED:
        raise ImportRetryDenied
    if job.batch_id is None:
        raise ImportNotFound
    job.status = JobStatus.QUEUED
    job.progress = 0
    job.error_code = None
    job.error_message = None
    job.started_at = None
    job.finished_at = None
    _sync_batch_status(session, job.batch_id)
    session.commit()
    return job.batch_id, job.id


def record_worker_error(job_id: UUID, *, final: bool) -> None:
    """Record a transient retry or terminal worker failure without exposing internals."""
    factory = get_session_factory()
    with factory.begin() as session:
        job = session.scalar(
            select(ProcessingJob).where(ProcessingJob.id == job_id).with_for_update()
        )
        if job is None or job.status in TERMINAL_JOB_STATUSES:
            return
        if final:
            job.status = JobStatus.FAILED
            job.progress = 100
            job.error_code = "worker_error"
            job.error_message = "Le traitement a échoué après plusieurs tentatives. Tu peux relancer le fichier."
            job.finished_at = datetime.now(UTC)
        else:
            job.status = JobStatus.QUEUED
            job.progress = 0
            job.error_code = "worker_retrying"
            job.error_message = "Erreur temporaire; le worker va réessayer automatiquement."
            job.started_at = None
            job.finished_at = None
        _sync_batch_status(session, job.batch_id)


def validate_pdf_content(content: bytes, max_pages: int = 2000) -> int:
    """Check PDF readability only; this function performs neither OCR nor classification."""
    try:
        from io import BytesIO

        reader = PdfReader(BytesIO(content), strict=False)
        if reader.is_encrypted:
            raise InvalidPdf("encrypted_pdf", "Le PDF est chiffré et ne peut pas être lu.")
        page_count = len(reader.pages)
        if page_count == 0:
            raise InvalidPdf("empty_pdf", "Le PDF ne contient aucune page.")
        if page_count > max_pages:
            raise InvalidPdf("too_many_pages", "Le PDF dépasse la limite de 2 000 pages.")
        for page in reader.pages:
            _ = page.mediabox
        return page_count
    except InvalidPdf:
        raise
    except Exception as error:
        raise InvalidPdf("unreadable_pdf", "Le fichier n’est pas un PDF lisible.") from error


def validate_pdf_path(path: Path, max_pages: int = 2000) -> int:
    """Compatibility wrapper for local filesystem callers and existing tests."""
    try:
        return validate_pdf_content(path.read_bytes(), max_pages)
    except OSError:
        raise


def _start_job(job_id: UUID) -> str | None:
    factory = get_session_factory()
    with factory.begin() as session:
        job = session.scalar(
            select(ProcessingJob).where(ProcessingJob.id == job_id).with_for_update()
        )
        # Celery can redeliver a task after a worker dies while the DB row is RUNNING.
        # Let that delivery finish; the locked terminal-state check in _finish_job keeps
        # the catalogue write idempotent if an earlier delivery is still completing.
        if job is None or job.status not in {JobStatus.QUEUED, JobStatus.RUNNING}:
            return None
        if job.document.status != DocumentStatus.RECEIVED:
            return None
        if job.status == JobStatus.QUEUED:
            job.status = JobStatus.RUNNING
            job.progress = 10
        job.error_code = None
        job.error_message = None
        job.started_at = datetime.now(UTC)
        job.finished_at = None
        storage_key = job.document.storage_key
        _sync_batch_status(session, job.batch_id)
        return storage_key


def _finish_job(job_id: UUID, *, page_count: int | None = None, error: InvalidPdf | None = None) -> None:
    factory = get_session_factory()
    with factory.begin() as session:
        job = session.scalar(
            select(ProcessingJob).where(ProcessingJob.id == job_id).with_for_update()
        )
        if job is None or job.status in TERMINAL_JOB_STATUSES:
            return
        document = job.document
        if error is not None:
            job.status = JobStatus.FAILED
            job.progress = 100
            job.error_code = error.code
            job.error_message = error.message
            document.status = DocumentStatus.REJECTED
        else:
            if document.memory_id is None:
                memory: Memory = create_memory(session)
                document.memory_id = memory.id
                session.add(
                    AuditLog(
                        actor_id=job.requested_by_id,
                        action="memory.import",
                        target_type="memory",
                        target_id=str(memory.id),
                        outcome="success",
                        details={
                            "document_id": str(document.id),
                            "batch_id": str(job.batch_id),
                            "pdf_pages": page_count,
                            "ocr": "pending_axis_1",
                        },
                    )
                )
            document.status = DocumentStatus.READY
            job.status = JobStatus.SUCCEEDED
            job.progress = 100
            job.model_versions = {
                "pipeline": "pdf-validation-only",
                "pdf_pages": page_count,
                "ocr": "pending_axis_1",
                "classification": "pending_axis_1",
            }
            job.error_code = None
            job.error_message = None
        job.finished_at = datetime.now(UTC)
        _sync_batch_status(session, job.batch_id)


def process_import_job(job_id: UUID, settings: Settings) -> None:
    storage_key = _start_job(job_id)
    if storage_key is None:
        return
    try:
        content = read_private_file(settings.storage_root, storage_key, settings)
        page_count = validate_pdf_content(content)
    except InvalidPdf as error:
        _finish_job(job_id, error=error)
        return
    _finish_job(job_id, page_count=page_count)


def catalogue_csv_rows(
    session: Session, batch_id: UUID
) -> list[tuple[ProcessingJob, DocumentSource, Memory]]:
    rows = session.execute(
        select(ProcessingJob, DocumentSource, Memory)
        .join(DocumentSource, DocumentSource.id == ProcessingJob.document_id)
        .join(Memory, Memory.id == DocumentSource.memory_id)
        .where(ProcessingJob.batch_id == batch_id)
        .options(
            joinedload(Memory.program),
            selectinload(Memory.participants).joinedload(MemoryParticipant.person),
        )
        .order_by(ProcessingJob.idempotency_key)
    ).all()
    return [(job, document, memory) for job, document, memory in rows]
