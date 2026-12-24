"""Durable PDF/image import workflow with asynchronous Axe 1 extraction."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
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
from backend.db.models.catalog import Memory, Program
from backend.db.models.identity import User
from backend.db.models.ingestion import (
    Axis1DocumentIdentifier,
    DocumentSource,
    ExtractionResult,
    ImportBatch,
    ProcessingJob,
)
from backend.db.repositories.memories import create_memory
from backend.db.repositories.memories import update_memory
from backend.db.repositories.people import ParticipantInput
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
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"
GENERIC_MEDIA_TYPES = {"", "application/octet-stream"}
IMAGE_MAX_PIXELS = 25_000_000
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
    """A source upload staged as a PDF for storage and downstream reading."""

    original_filename: str
    media_type: str
    storage_key: str
    size_bytes: int
    sha256: str
    stored: bool
    source_filename: str | None = None
    source_media_type: str | None = None
    source_size_bytes: int | None = None
    source_sha256: str | None = None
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
    """Validate PDF/JPEG/PNG bytes and persist a canonical PDF privately.

    Images are decoded and normalized into a one-page PDF before storage. This
    keeps the document reader and the Axis 1 PDF inference contract consistent.
    The source name, MIME type, size and digest are retained separately.
    """
    import warnings

    safe_source_name = _safe_filename(filename)
    suffix = Path(safe_source_name).suffix.casefold()
    declared_type = (content_type or "").split(";", 1)[0].strip().casefold()
    expected_types = {
        ".pdf": {"application/pdf", *GENERIC_MEDIA_TYPES},
        ".jpg": {"image/jpeg", *GENERIC_MEDIA_TYPES},
        ".jpeg": {"image/jpeg", *GENERIC_MEDIA_TYPES},
        ".png": {"image/png", *GENERIC_MEDIA_TYPES},
    }
    errors: list[tuple[str, str]] = []
    if suffix not in expected_types:
        errors.append(("unsupported_type", "Formats acceptés : PDF, JPG et PNG."))
    elif declared_type not in expected_types[suffix]:
        errors.append(("unsupported_type", "L’extension et le type MIME du fichier ne correspondent pas."))

    source_type = {
        ".pdf": "application/pdf",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
    }.get(suffix, declared_type or "application/octet-stream")
    if suffix == ".pdf":
        stored_filename = safe_source_name
    elif suffix in {".jpg", ".jpeg", ".png"}:
        stored_filename = f"{Path(safe_source_name).stem or 'memoire'}.pdf"[:255]
    else:
        stored_filename = safe_source_name
    storage_key = f"imports/{batch_id}/{uuid4().hex}.pdf"
    work_directory = Path(gettempdir()) / f"mnemia-import-{uuid4().hex}"
    source_path = work_directory / f"source{suffix if suffix in expected_types else '.upload'}"
    pdf_path = work_directory / "normalized.pdf"
    source_digest = sha256()
    source_prefix = bytearray()
    source_size = 0
    total_limit_hit = False
    try:
        if remaining_batch_bytes <= 0:
            errors.append(("batch_too_large", "La taille totale du lot dépasse la limite configurée."))
        work_directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        temp_file = (
            source_path.open("xb")
            if suffix in expected_types and declared_type in expected_types[suffix] and remaining_batch_bytes > 0
            else None
        )
        try:
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                source_digest.update(chunk)
                source_size += len(chunk)
                if len(source_prefix) < 1024:
                    source_prefix.extend(chunk[: 1024 - len(source_prefix)])
                if source_size > settings.max_upload_bytes:
                    errors.insert(0, ("file_too_large", "Le fichier dépasse la limite de 50 Mio."))
                    break
                if source_size > remaining_batch_bytes:
                    total_limit_hit = True
                    errors.insert(0, ("batch_too_large", "La taille totale du lot dépasse la limite configurée."))
                    break
                if temp_file is not None:
                    temp_file.write(chunk)
            if temp_file is not None:
                temp_file.close()
                temp_file = None
        finally:
            if temp_file is not None:
                temp_file.close()

        if source_size == 0 and not errors:
            errors.append(("empty_file", "Le fichier envoyé est vide."))
        signature_ok = (
            PDF_SIGNATURE in source_prefix
            if suffix == ".pdf"
            else source_prefix.startswith(PNG_SIGNATURE)
            if suffix == ".png"
            else source_prefix.startswith(JPEG_SIGNATURE)
            if suffix in {".jpg", ".jpeg"}
            else False
        )
        if not errors and not signature_ok:
            errors.append(("invalid_signature", "La signature réelle du fichier ne correspond pas à son format."))

        if not errors:
            if suffix == ".pdf":
                source_path.replace(pdf_path)
            else:
                try:
                    from PIL import Image, ImageOps

                    with warnings.catch_warnings():
                        warnings.simplefilter("error", Image.DecompressionBombWarning)
                        with Image.open(source_path) as opened:
                            expected_format = "PNG" if suffix == ".png" else "JPEG"
                            if opened.format != expected_format:
                                raise InvalidPdf("invalid_signature", "Le contenu de l’image ne correspond pas à son extension.")
                            if getattr(opened, "n_frames", 1) != 1:
                                raise InvalidPdf("unsupported_image", "Les images animées ou multipages ne sont pas acceptées.")
                            if opened.width <= 0 or opened.height <= 0 or opened.width * opened.height > IMAGE_MAX_PIXELS:
                                raise InvalidPdf("image_dimensions", "L’image dépasse la résolution maximale autorisée (25 mégapixels).")
                            opened.verify()
                        with Image.open(source_path) as opened:
                            opened.load()
                            image = ImageOps.exif_transpose(opened)
                            if image.mode in ("RGBA", "LA", "PA", "P"):
                                image = image.convert("RGBA")
                                background = Image.new("RGB", image.size, "white")
                                background.paste(image, mask=image.getchannel("A"))
                                image = background
                            else:
                                image = image.convert("RGB")
                            page_width_inches = 210 / 25.4 if image.width <= image.height else 297 / 25.4
                            resolution = image.width / page_width_inches
                            image.save(pdf_path, "PDF", resolution=resolution, quality=95)
                except InvalidPdf:
                    raise
                except Exception as error:
                    raise InvalidPdf("unreadable_image", "L’image JPG/PNG est corrompue ou illisible.") from error

            stored_size = pdf_path.stat().st_size
            if stored_size <= 0:
                raise InvalidPdf("empty_file", "Le document normalisé est vide.")
            if stored_size > settings.max_upload_bytes:
                raise InvalidPdf("normalized_file_too_large", "Le PDF normalisé dépasse la limite de 50 Mio.")
            if suffix == ".pdf":
                # Readability is checked again by the worker immediately before Axis 1.
                staged_digest = source_digest.hexdigest()
            else:
                staged_digest = sha256(pdf_path.read_bytes()).hexdigest()
            destination = (
                private_file_path(settings.storage_root, storage_key, settings)
                if settings.storage_backend == "filesystem"
                else None
            )
            if destination is not None:
                destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                private_temp = destination.with_name(f".{destination.name}.{uuid4().hex}.tmp")
                try:
                    pdf_path.replace(private_temp)
                    private_temp.chmod(0o600)
                    private_temp.replace(destination)
                finally:
                    private_temp.unlink(missing_ok=True)
            else:
                save_private_file_from_path(settings.storage_root, storage_key, pdf_path, settings)
            return StagedPdf(
                original_filename=stored_filename,
                media_type="application/pdf",
                storage_key=storage_key,
                size_bytes=stored_size,
                sha256=staged_digest,
                stored=True,
                source_filename=safe_source_name,
                source_media_type=source_type,
                source_size_bytes=source_size,
                source_sha256=source_digest.hexdigest(),
            )
    except InvalidPdf as error:
        errors.append((error.code, error.message))
    except OSError:
        errors.append(("file_io_error", "L’API n’a pas pu lire ou stocker ce fichier."))
    finally:
        if work_directory.exists():
            for path in work_directory.iterdir():
                path.unlink(missing_ok=True)
            work_directory.rmdir()

    if total_limit_hit and source_size <= settings.max_upload_bytes:
        source_digest.update(b"mnemia-batch-limit")
    return StagedPdf(
        original_filename=stored_filename,
        media_type="application/pdf",
        storage_key=storage_key,
        size_bytes=min(source_size, settings.max_upload_bytes),
        sha256=source_digest.hexdigest(),
        stored=False,
        source_filename=safe_source_name,
        source_media_type=source_type,
        source_size_bytes=min(source_size, settings.max_upload_bytes),
        source_sha256=source_digest.hexdigest(),
        error_code=errors[0][0] if errors else "file_io_error",
        error_message=errors[0][1] if errors else "L’API n’a pas pu traiter ce fichier.",
    )


def discard_staged_uploads(settings: Settings, files: list[StagedPdf]) -> None:
    for file in files:
        if file.stored:
            delete_private_file(settings.storage_root, file.storage_key, settings)


def _request_key(user: User, key: str) -> str:
    return sha256(f"{user.id}:{key}".encode("utf-8")).hexdigest()


def _manifest(files: list[StagedPdf]) -> list[tuple[str, str, str, int]]:
    return [
        (
            file.source_filename or file.original_filename,
            file.source_media_type or file.media_type,
            file.source_sha256 or file.sha256,
            file.source_size_bytes if file.source_size_bytes is not None else file.size_bytes,
        )
        for file in files
    ]


def _stored_manifest(session: Session, batch_id: UUID) -> list[tuple[str, str, str, int]]:
    rows = session.execute(
        select(
            DocumentSource.original_filename,
            DocumentSource.media_type,
            DocumentSource.sha256,
            DocumentSource.size_bytes,
            DocumentSource.source_filename,
            DocumentSource.source_media_type,
            DocumentSource.source_sha256,
            DocumentSource.source_size_bytes,
        )
        .join(ProcessingJob, ProcessingJob.document_id == DocumentSource.id)
        .where(ProcessingJob.batch_id == batch_id)
        .order_by(ProcessingJob.idempotency_key)
    ).all()
    return [
        (
            source_name or name,
            source_media or media,
            source_digest or digest,
            source_size if source_size is not None else size,
        )
        for (
            name,
            media,
            digest,
            size,
            source_name,
            source_media,
            source_digest,
            source_size,
        ) in rows
    ]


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
            source_filename=staged.source_filename or staged.original_filename,
            source_media_type=staged.source_media_type or staged.media_type,
            source_size_bytes=(
                staged.source_size_bytes
                if staged.source_size_bytes is not None
                else staged.size_bytes
            ),
            source_sha256=staged.source_sha256 or staged.sha256,
            kind=DocumentKind.MEMORY_PDF,
            status=DocumentStatus.RECEIVED if staged.stored else DocumentStatus.REJECTED,
            size_bytes=staged.size_bytes,
            sha256=staged.sha256,
            storage_key=staged.storage_key,
            is_temporary=False,
        )
        session.add(document)
        session.flush()
        if staged.stored:
            # The integer sequence is durable across retries and maps to Axe 1's
            # reserved real-document range MNM-400001..MNM-499999.
            session.add(Axis1DocumentIdentifier(document_id=document.id))
            session.flush()
        job = ProcessingJob(
            batch_id=batch_id,
            document=document,
            requested_by_id=user.id,
            job_type=JobType.MEMORY_IMPORT,
            status=JobStatus.QUEUED if staged.stored else JobStatus.FAILED,
            progress=0 if staged.stored else 100,
            idempotency_key=f"{key}:{position:03d}",
            model_versions={"pipeline": "axe1", "axis_1": "queued"},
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


def _start_job(job_id: UUID) -> tuple[str, str] | None:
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
        identifier = session.scalar(
            select(Axis1DocumentIdentifier).where(
                Axis1DocumentIdentifier.document_id == job.document_id
            )
        )
        if identifier is None:
            identifier = Axis1DocumentIdentifier(document_id=job.document_id)
            session.add(identifier)
            session.flush()
        _sync_batch_status(session, job.batch_id)
        return storage_key, identifier.doc_id


def _finish_job(
    job_id: UUID,
    *,
    page_count: int | None = None,
    axis1_result: dict | None = None,
    axis1_doc_id: str | None = None,
    model_version: str | None = None,
    error: InvalidPdf | None = None,
) -> None:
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
            if axis1_result is None or axis1_doc_id is None or model_version is None:
                raise RuntimeError("Le résultat d’analyse Axe 1 manque pour terminer l’import.")
            status = axis1_result.get("status")
            if status not in {"succeeded", "not_recognized", "failed"}:
                raise RuntimeError("Le statut Axe 1 ne respecte pas le contrat de résultat.")
            extraction = axis1_result.get("extraction")
            if not isinstance(extraction, dict):
                raise RuntimeError("Le bloc d’extraction Axe 1 est absent ou invalide.")
            scores = extraction.get("classification_scores") or {}
            zones = extraction.get("zones") or []
            fields_raw = extraction.get("fields_raw") or {}
            normalized = extraction.get("fields_normalized") or {}
            if not all(isinstance(value, dict) for value in (scores, fields_raw, normalized)) or not isinstance(zones, list):
                raise RuntimeError("Les champs d’extraction Axe 1 ne respectent pas leurs types.")
            raw = {
                "fields": fields_raw,
                "document": axis1_result.get("document"),
                "review_reasons": axis1_result.get("review_reasons", []),
                "confidence": axis1_result.get("confidence"),
                "timings": axis1_result.get("timings", {}),
                "source_file": {
                    "filename": document.source_filename or document.original_filename,
                    "media_type": document.source_media_type or document.media_type,
                    "size_bytes": document.source_size_bytes or document.size_bytes,
                    "sha256": document.source_sha256 or document.sha256,
                },
                "axis1_doc_id": axis1_doc_id,
                "contract_version": axis1_result.get("contract_version"),
                "page_count": page_count,
            }
            job.model_versions = {
                **(axis1_result.get("model_versions") or {}),
                "axis1_doc_id": axis1_doc_id,
                "axis1_contract": axis1_result.get("contract_version"),
                "pdf_pages": page_count,
                "source_media_type": document.source_media_type or document.media_type,
            }
            session.add(
                ExtractionResult(
                    job_id=job.id,
                    document_id=document.id,
                    classification_scores=scores,
                    zones=zones,
                    fields_raw=raw,
                    fields_normalized=normalized,
                )
            )

            if status == "failed":
                document.status = DocumentStatus.REJECTED
                job.status = JobStatus.FAILED
                job.error_code = _axis1_text(axis1_result.get("error_code")) or "axis1_document_error"
                job.error_message = _axis1_text(axis1_result.get("error_message")) or "Axe 1 n’a pas pu lire ce document."
            elif status == "not_recognized":
                document.status = DocumentStatus.REJECTED
                job.status = JobStatus.NOT_RECOGNIZED
                job.error_code = _axis1_text(axis1_result.get("error_code")) or "not_a_memory"
                job.error_message = _axis1_text(axis1_result.get("error_message")) or "Le document n’a pas été reconnu comme un mémoire."
            else:
                memory_fields = axis1_result.get("memory")
                if not isinstance(memory_fields, dict):
                    raise RuntimeError("Axe 1 a classé le document comme mémoire sans proposer de fiche.")
                theme = _axis1_text(memory_fields.get("theme"))
                abstract = _axis1_text(memory_fields.get("abstract"))
                year = _axis1_year(memory_fields.get("year"))
                authors = _axis1_people(memory_fields.get("authors"))
                supervisors = _axis1_people(memory_fields.get("supervisors"))
                program_code = _axis1_text(memory_fields.get("program_code"))
                program = None
                if program_code:
                    program = session.scalar(
                        select(Program).where(
                            Program.is_active.is_(True),
                            Program.code.ilike(program_code.strip()),
                        )
                    )
                document.status = DocumentStatus.READY
                if document.memory_id is None:
                    memory: Memory = create_memory(
                        session,
                        theme=theme,
                        abstract=abstract,
                        year=year,
                        program=program,
                        authors=authors,
                        supervisors=supervisors,
                    )
                    document.memory_id = memory.id
                else:
                    memory = document.memory
                    update_memory(
                        session,
                        memory,
                        {"theme": theme, "abstract": abstract, "year": year, "program": program},
                        authors=authors,
                        supervisors=supervisors,
                    )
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
                            "axis1_doc_id": axis1_doc_id,
                            "axis1_version": job.model_versions.get("pipeline"),
                            "program_code": program_code if program else None,
                        },
                    )
                )
                job.status = JobStatus.SUCCEEDED
            job.progress = 100
            if status == "succeeded":
                job.error_code = None
                job.error_message = None
        job.finished_at = datetime.now(UTC)
        _sync_batch_status(session, job.batch_id)


def _axis1_text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def _axis1_people(value: object) -> list[ParticipantInput]:
    if not isinstance(value, list):
        return []
    people: list[ParticipantInput] = []
    seen: set[str] = set()
    for item in value:
        if isinstance(item, dict):
            full_name = _axis1_text(item.get("full_name"))
            source_text = _axis1_text(item.get("source_text"))
        else:
            full_name = _axis1_text(item)
            source_text = None
        key = full_name.casefold() if full_name else ""
        if full_name and key not in seen:
            people.append(ParticipantInput(full_name, source_text=source_text))
            seen.add(key)
    return people


def _axis1_year(value: object) -> int | None:
    try:
        year = int(value) if isinstance(value, (str, int)) else None
    except ValueError:
        return None
    return year if year is not None and 1900 <= year <= 2100 else None


def process_import_job(job_id: UUID, settings: Settings) -> None:
    started = _start_job(job_id)
    if started is None:
        return
    storage_key, axis1_doc_id = started
    try:
        content = read_private_file(settings.storage_root, storage_key, settings)
        page_count = validate_pdf_content(content)
    except InvalidPdf as error:
        _finish_job(job_id, error=error)
        return
    from backend.services.imports.axe1_pipeline import analyze_pdf

    from tempfile import NamedTemporaryFile

    factory = get_session_factory()
    with factory() as session:
        programs = [
            {"code": program.code, "name": program.name}
            for program in session.scalars(
                select(Program).where(Program.is_active.is_(True)).order_by(Program.code)
            )
        ]

    with NamedTemporaryFile(prefix=f"{axis1_doc_id}_", suffix=".pdf") as temporary:
        temporary.write(content)
        temporary.flush()
        result = analyze_pdf(
            Path(temporary.name),
            doc_id=axis1_doc_id,
            model_version=settings.axe1_model_version,
            programs=programs,
            settings=settings,
        )
    _finish_job(
        job_id,
        page_count=page_count,
        axis1_result=result,
        axis1_doc_id=axis1_doc_id,
        model_version=settings.axe1_model_version,
    )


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
