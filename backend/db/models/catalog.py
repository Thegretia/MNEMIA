from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    Uuid,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from backend.db.models._types import enum_type
from backend.domain.enums import AccessLevel, ParticipantType, PublicationStatus, ReviewStatus

if TYPE_CHECKING:
    from backend.db.models.assistant import ChatSession
    from backend.db.models.identity import User
    from backend.db.models.ingestion import DocumentSource


class Program(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "programs"

    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, unique=True)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)

    memories: Mapped[list[Memory]] = relationship(back_populates="program")


class Person(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "people"
    __table_args__ = (Index("ix_people_normalized_name", "normalized_name"),)

    full_name: Mapped[str] = mapped_column(String(180), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(180), nullable=False)
    affiliation: Mapped[str | None] = mapped_column(String(180), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)

    participations: Mapped[list[MemoryParticipant]] = relationship(back_populates="person")


class Memory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "memories"
    __table_args__ = (
        CheckConstraint("publication_status != 'published' OR review_status = 'approved'", name="published_requires_review"),
        CheckConstraint("publication_status != 'published' OR theme IS NOT NULL", name="published_requires_theme"),
        CheckConstraint("access_level != 'embargoed' OR embargo_until IS NOT NULL", name="embargo_requires_date"),
        Index("ix_memories_year_program", "year", "program_id"),
        Index("ix_memories_publication_access", "publication_status", "access_level"),
    )

    # Vide tant que l’extraction ou le personnel ne l’a pas trouvé (RG06).
    theme: Mapped[str | None] = mapped_column(Text, nullable=True)
    abstract: Mapped[str | None] = mapped_column(Text, nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    program_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("programs.id", ondelete="SET NULL"), nullable=True
    )
    publication_status: Mapped[PublicationStatus] = mapped_column(
        enum_type(PublicationStatus, "publication_status"),
        nullable=False,
        default=PublicationStatus.NEEDS_REVIEW,
    )
    access_level: Mapped[AccessLevel] = mapped_column(
        enum_type(AccessLevel, "access_level"), nullable=False, default=AccessLevel.NORMAL
    )
    embargo_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    review_status: Mapped[ReviewStatus] = mapped_column(
        enum_type(ReviewStatus, "review_status"),
        nullable=False,
        default=ReviewStatus.NOT_REVIEWED,
    )
    reviewed_by_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    program: Mapped[Program | None] = relationship(back_populates="memories")
    participants: Mapped[list[MemoryParticipant]] = relationship(
        back_populates="memory", cascade="all, delete-orphan", order_by="MemoryParticipant.position"
    )
    documents: Mapped[list[DocumentSource]] = relationship(back_populates="memory")
    indexed_passages: Mapped[list[IndexedPassage]] = relationship(
        back_populates="memory", cascade="all, delete-orphan"
    )
    chat_sessions: Mapped[list[ChatSession]] = relationship(
        back_populates="memory", cascade="all, delete-orphan"
    )


class MemoryParticipant(Base):
    __tablename__ = "memory_participants"
    __table_args__ = (
        UniqueConstraint("memory_id", "participant_type", "position", name="uq_memory_participant_order"),
        Index("ix_memory_participants_person", "person_id"),
    )

    memory_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("memories.id", ondelete="CASCADE"), primary_key=True
    )
    person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("people.id", ondelete="RESTRICT"), primary_key=True
    )
    participant_type: Mapped[ParticipantType] = mapped_column(
        enum_type(ParticipantType, "participant_type"), primary_key=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    memory: Mapped[Memory] = relationship(back_populates="participants")
    person: Mapped[Person] = relationship(back_populates="participations")


class IndexedPassage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "indexed_passages"
    __table_args__ = (
        UniqueConstraint(
            "memory_id", "document_id", "page_number", "chunk_number", name="uq_passage_source_position"
        ),
        Index("ix_indexed_passages_memory_page", "memory_id", "page_number"),
        Index("ix_indexed_passages_content_hash", "content_hash"),
        Index("ix_indexed_passages_document", "document_id"),
    )

    memory_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("memories.id", ondelete="CASCADE"), nullable=False
    )
    document_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document_sources.id", ondelete="SET NULL"), nullable=True
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_number: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    memory: Mapped[Memory] = relationship(back_populates="indexed_passages")
    document: Mapped[DocumentSource | None] = relationship(back_populates="indexed_passages")
    embeddings: Mapped[list[PassageEmbedding]] = relationship(
        back_populates="passage", cascade="all, delete-orphan"
    )


class PassageEmbedding(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Embeddings are model-versioned; dimension is recorded instead of guessed in code."""

    __tablename__ = "passage_embeddings"
    __table_args__ = (
        UniqueConstraint("passage_id", "model_name", name="uq_passage_embedding_model"),
        Index("ix_passage_embeddings_model_dimension", "model_name", "dimensions"),
        CheckConstraint("dimensions > 0", name="embedding_dimensions_positive"),
    )

    passage_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("indexed_passages.id", ondelete="CASCADE"), nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(160), nullable=False)
    dimensions: Mapped[int] = mapped_column(Integer, nullable=False)
    vector: Mapped[list[float] | None] = mapped_column(
        Vector().with_variant(JSON(), "sqlite"), nullable=True
    )

    passage: Mapped[IndexedPassage] = relationship(back_populates="embeddings")
