from __future__ import annotations

from datetime import datetime
from typing import Any, TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    Uuid,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from backend.db.models._types import enum_type
from backend.domain.enums import BatchStatus, DocumentKind, DocumentStatus, JobStatus, JobType

if TYPE_CHECKING:
    from backend.db.models.catalog import IndexedPassage, Memory
    from backend.db.models.identity import User


class DocumentSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "document_sources"
    __table_args__ = (
        CheckConstraint("size_bytes >= 0 AND size_bytes <= 52428800", name="file_size_limit"),
        CheckConstraint(
            "source_size_bytes IS NULL OR (source_size_bytes >= 0 AND source_size_bytes <= 52428800)",
            name="source_file_size_limit",
        ),
        Index("ix_document_sources_sha256", "sha256"),
        Index("ix_document_sources_memory", "memory_id"),
    )

    memory_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("memories.id", ondelete="SET NULL"), nullable=True
    )
    uploaded_by_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    media_type: Mapped[str] = mapped_column(String(120), nullable=False)
    source_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_media_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    source_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    source_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    kind: Mapped[DocumentKind] = mapped_column(
        enum_type(DocumentKind, "document_kind"), nullable=False
    )
    status: Mapped[DocumentStatus] = mapped_column(
        enum_type(DocumentStatus, "document_status"),
        nullable=False,
        default=DocumentStatus.RECEIVED,
    )
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    is_temporary: Mapped[bool] = mapped_column(nullable=False, default=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    memory: Mapped[Memory | None] = relationship(back_populates="documents")
    uploaded_by: Mapped[User] = relationship(
        back_populates="uploaded_documents", foreign_keys=[uploaded_by_id]
    )
    jobs: Mapped[list[ProcessingJob]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )
    extraction_results: Mapped[list[ExtractionResult]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )
    indexed_passages: Mapped[list[IndexedPassage]] = relationship(back_populates="document")
    axis1_identifier: Mapped[Axis1DocumentIdentifier | None] = relationship(
        back_populates="document", uselist=False, cascade="all, delete-orphan"
    )


class Axis1DocumentIdentifier(Base):
    """Stable Axe 1 ``MNM-xxxxxx`` identifier assigned to one stored PDF."""

    __tablename__ = "axis1_document_identifiers"
    __table_args__ = (
        CheckConstraint("id >= 1 AND id <= 99999", name="axis1_identifier_range"),
        UniqueConstraint("document_id", name="uq_axis1_document_identifiers_document_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document_sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    document: Mapped[DocumentSource] = relationship(back_populates="axis1_identifier")

    @property
    def doc_id(self) -> str:
        # Keep new application imports in Axe 1's reserved real-document range.
        return f"MNM-{400_000 + self.id:06d}"


class ImportBatch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "import_batches"
    __table_args__ = (
        CheckConstraint("total_files >= 0", name="total_files_nonnegative"),
        CheckConstraint(
            "processed_files >= 0 AND processed_files <= total_files",
            name="processed_files_range",
        ),
        CheckConstraint(
            "succeeded_files >= 0 AND failed_files >= 0",
            name="batch_result_counts_nonnegative",
        ),
        Index("ix_import_batches_creator_status", "created_by_id", "status"),
    )

    created_by_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[BatchStatus] = mapped_column(
        enum_type(BatchStatus, "batch_status"), nullable=False, default=BatchStatus.QUEUED
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(160), nullable=True, unique=True)
    total_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    processed_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    succeeded_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_by: Mapped[User] = relationship(
        back_populates="import_batches", foreign_keys=[created_by_id]
    )
    jobs: Mapped[list[ProcessingJob]] = relationship(back_populates="batch")


class ProcessingJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "processing_jobs"
    __table_args__ = (
        CheckConstraint("progress >= 0 AND progress <= 100", name="progress_range"),
        UniqueConstraint("idempotency_key", name="uq_processing_jobs_idempotency_key"),
        Index("ix_processing_jobs_document_status", "document_id", "status"),
        Index("ix_processing_jobs_batch_status", "batch_id", "status"),
    )

    batch_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("import_batches.id", ondelete="SET NULL"), nullable=True
    )
    document_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document_sources.id", ondelete="CASCADE"), nullable=False
    )
    requested_by_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    job_type: Mapped[JobType] = mapped_column(enum_type(JobType, "job_type"), nullable=False)
    status: Mapped[JobStatus] = mapped_column(
        enum_type(JobStatus, "job_status"), nullable=False, default=JobStatus.QUEUED
    )
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    idempotency_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    model_versions: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    document: Mapped[DocumentSource] = relationship(back_populates="jobs")
    batch: Mapped[ImportBatch | None] = relationship(back_populates="jobs")
    requested_by: Mapped[User] = relationship(
        back_populates="requested_jobs", foreign_keys=[requested_by_id]
    )
    extraction_result: Mapped[ExtractionResult | None] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )


class ExtractionResult(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "extraction_results"

    job_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("processing_jobs.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    document_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document_sources.id", ondelete="CASCADE"), nullable=False
    )
    classification_scores: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    zones: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    fields_raw: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    fields_normalized: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    job: Mapped[ProcessingJob] = relationship(back_populates="extraction_result")
    document: Mapped[DocumentSource] = relationship(back_populates="extraction_results")
