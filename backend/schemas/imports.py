"""API views for asynchronous PDF/JPG/PNG import batches and files."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from backend.db.models.ingestion import ImportBatch
from backend.domain.enums import BatchStatus, DocumentStatus, JobStatus


class ImportFileRead(BaseModel):
    job_id: UUID
    document_id: UUID
    memory_id: UUID | None
    axis1_doc_id: str | None = None
    filename: str
    stored_filename: str | None = None
    source_media_type: str | None = None
    document_status: DocumentStatus
    status: JobStatus
    progress: int = Field(ge=0, le=100)
    pdf_pages: int | None = None
    warnings: list[str] = Field(default_factory=list)
    error_code: str | None = None
    error_message: str | None = None


class ImportBatchRead(BaseModel):
    id: UUID
    status: BatchStatus
    total_files: int
    processed_files: int
    succeeded_files: int
    failed_files: int
    progress: int = Field(ge=0, le=100)
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    files: list[ImportFileRead]


class CatalogueApplyItemRead(BaseModel):
    doc_id: str
    filename: str
    outcome: Literal[
        "applied",
        "already_applied",
        "not_in_batch",
        "ambiguous_filename",
        "import_not_succeeded",
        "memory_not_pending",
        "conflict",
    ]
    memory_id: UUID | None = None
    detail: str | None = None


class CatalogueApplyRead(BaseModel):
    batch_id: UUID
    total_rows: int
    applied: int
    already_applied: int
    not_in_batch: int
    ambiguous_filename: int
    import_not_succeeded: int
    memory_not_pending: int
    conflicts: int
    items: list[CatalogueApplyItemRead]


def import_batch_read(batch: ImportBatch) -> ImportBatchRead:
    jobs = sorted(batch.jobs, key=lambda job: job.idempotency_key or "")
    files = [
        ImportFileRead(
            job_id=job.id,
            document_id=job.document.id,
            memory_id=job.document.memory_id,
            axis1_doc_id=(
                job.document.axis1_identifier.doc_id
                if job.document.axis1_identifier is not None
                else None
            ),
            filename=job.document.source_filename or job.document.original_filename,
            stored_filename=job.document.original_filename,
            source_media_type=job.document.source_media_type or job.document.media_type,
            document_status=job.document.status,
            status=job.status,
            progress=job.progress,
            pdf_pages=job.model_versions.get("pdf_pages"),
            warnings=job.model_versions.get("warnings", []),
            error_code=job.error_code,
            error_message=job.error_message,
        )
        for job in jobs
    ]
    progress = (
        100
        if batch.total_files == 0
        else round(sum(job.progress for job in jobs) / batch.total_files)
    )
    return ImportBatchRead(
        id=batch.id,
        status=batch.status,
        total_files=batch.total_files,
        processed_files=batch.processed_files,
        succeeded_files=batch.succeeded_files,
        failed_files=batch.failed_files,
        progress=progress,
        created_at=batch.created_at,
        started_at=batch.started_at,
        finished_at=batch.finished_at,
        files=files,
    )
