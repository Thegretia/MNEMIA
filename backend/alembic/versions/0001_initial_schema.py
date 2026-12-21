"""Initial MNEMIA domain schema.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-15
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


revision: str = "0001_initial"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the bootstrap schema; later changes must use new revisions."""
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # The initial model snapshot is frozen here. Do not replace this with a
    # runtime Base.metadata.create_all(): old revisions must not change when
    # developers add or edit ORM models.
    op.create_table(
        "roles",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("parent_role_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("is_system_role", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["parent_role_id"], ["roles.id"], name="fk_roles_parent_role_id_roles", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_roles"),
        sa.UniqueConstraint("code", name="uq_roles_code"),
    )
    op.create_table(
        "programs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_programs"),
        sa.UniqueConstraint("code", name="uq_programs_code"),
        sa.UniqueConstraint("name", name="uq_programs_name"),
    )
    op.create_table(
        "people",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("full_name", sa.String(length=180), nullable=False),
        sa.Column("normalized_name", sa.String(length=180), nullable=False),
        sa.Column("affiliation", sa.String(length=180), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_people"),
    )
    op.create_index("ix_people_normalized_name", "people", ["normalized_name"])
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("full_name", sa.String(length=180), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("matricule", sa.String(length=80), nullable=True),
        sa.Column("grade", sa.String(length=120), nullable=True),
        sa.Column("account_status", sa.String(length=8), nullable=False),
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_login_attempts", sa.Integer(), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("token_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("account_status IN ('pending', 'active', 'disabled')", name="ck_users_account_status"),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("matricule", name="uq_users_matricule"),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("uq_users_email_ci", "users", [sa.text("lower(email)")], unique=True)
    op.create_index("ix_users_account_status", "users", ["account_status"])
    op.create_table(
        "memories",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("theme", sa.Text(), nullable=False),
        sa.Column("abstract", sa.Text(), nullable=True),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("program_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("publication_status", sa.String(length=12), nullable=False),
        sa.Column("access_level", sa.String(length=12), nullable=False),
        sa.Column("embargo_until", sa.Date(), nullable=True),
        sa.Column("review_status", sa.String(length=16), nullable=False),
        sa.Column("reviewed_by_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("publication_status IN ('needs_review', 'published', 'unpublished', 'archived')", name="ck_memories_publication_status"),
        sa.CheckConstraint("access_level IN ('normal', 'confidential', 'embargoed')", name="ck_memories_access_level"),
        sa.CheckConstraint("review_status IN ('not_reviewed', 'approved', 'needs_correction', 'rejected')", name="ck_memories_review_status"),
        sa.CheckConstraint("publication_status != 'published' OR review_status = 'approved'", name="ck_memories_published_requires_review"),
        sa.CheckConstraint("access_level != 'embargoed' OR embargo_until IS NOT NULL", name="ck_memories_embargo_requires_date"),
        sa.ForeignKeyConstraint(["program_id"], ["programs.id"], name="fk_memories_program_id_programs", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by_id"], ["users.id"], name="fk_memories_reviewed_by_id_users", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_memories"),
    )
    op.create_index("ix_memories_year_program", "memories", ["year", "program_id"])
    op.create_index("ix_memories_publication_access", "memories", ["publication_status", "access_level"])
    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("role_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("granted_by_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("granted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["granted_by_id"], ["users.id"], name="fk_user_roles_granted_by_id_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name="fk_user_roles_role_id_roles", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_user_roles_user_id_users", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "role_id", name="pk_user_roles"),
    )
    op.create_index("ix_user_roles_role_active", "user_roles", ["role_id", "is_active"])
    op.create_table(
        "memory_participants",
        sa.Column("memory_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("person_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("participant_type", sa.String(length=10), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("source_text", sa.Text(), nullable=True),
        sa.CheckConstraint("participant_type IN ('author', 'supervisor')", name="ck_memory_participants_participant_type"),
        sa.ForeignKeyConstraint(["memory_id"], ["memories.id"], name="fk_memory_participants_memory_id_memories", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["person_id"], ["people.id"], name="fk_memory_participants_person_id_people", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("memory_id", "person_id", "participant_type", name="pk_memory_participants"),
        sa.UniqueConstraint("memory_id", "participant_type", "position", name="uq_memory_participant_order"),
    )
    op.create_index("ix_memory_participants_person", "memory_participants", ["person_id"])
    op.create_table(
        "document_sources",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("memory_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("uploaded_by_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("media_type", sa.String(length=120), nullable=False),
        sa.Column("kind", sa.String(length=11), nullable=False),
        sa.Column("status", sa.String(length=8), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("is_temporary", sa.Boolean(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("size_bytes >= 0 AND size_bytes <= 52428800", name="ck_document_sources_file_size_limit"),
        sa.CheckConstraint("kind IN ('memory_pdf', 'cover_image', 'search_page')", name="ck_document_sources_document_kind"),
        sa.CheckConstraint("status IN ('received', 'ready', 'rejected', 'archived')", name="ck_document_sources_document_status"),
        sa.ForeignKeyConstraint(["memory_id"], ["memories.id"], name="fk_document_sources_memory_id_memories", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["uploaded_by_id"], ["users.id"], name="fk_document_sources_uploaded_by_id_users", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_document_sources"),
        sa.UniqueConstraint("storage_key", name="uq_document_sources_storage_key"),
    )
    op.create_index("ix_document_sources_sha256", "document_sources", ["sha256"])
    op.create_index("ix_document_sources_memory", "document_sources", ["memory_id"])
    op.create_table(
        "import_batches",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("created_by_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=21), nullable=False),
        sa.Column("idempotency_key", sa.String(length=160), nullable=True),
        sa.Column("total_files", sa.Integer(), nullable=False),
        sa.Column("processed_files", sa.Integer(), nullable=False),
        sa.Column("succeeded_files", sa.Integer(), nullable=False),
        sa.Column("failed_files", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('queued', 'running', 'completed', 'completed_with_errors', 'failed', 'cancelled')", name="ck_import_batches_batch_status"),
        sa.CheckConstraint("total_files >= 0", name="ck_import_batches_total_files_nonnegative"),
        sa.CheckConstraint("processed_files >= 0 AND processed_files <= total_files", name="ck_import_batches_processed_files_range"),
        sa.CheckConstraint("succeeded_files >= 0 AND failed_files >= 0", name="ck_import_batches_batch_result_counts_nonnegative"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], name="fk_import_batches_created_by_id_users", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_import_batches"),
        sa.UniqueConstraint("idempotency_key", name="uq_import_batches_idempotency_key"),
    )
    op.create_index("ix_import_batches_creator_status", "import_batches", ["created_by_id", "status"])
    op.create_table(
        "chat_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("memory_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["memory_id"], ["memories.id"], name="fk_chat_sessions_memory_id_memories", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_chat_sessions_user_id_users", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_chat_sessions"),
    )
    op.create_index("ix_chat_sessions_user_memory", "chat_sessions", ["user_id", "memory_id"])
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("actor_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("target_type", sa.String(length=100), nullable=True),
        sa.Column("target_id", sa.String(length=100), nullable=True),
        sa.Column("outcome", sa.String(length=40), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("request_id", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], name="fk_audit_logs_actor_id_users", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_audit_logs"),
    )
    op.create_index("ix_audit_logs_created_action", "audit_logs", ["created_at", "action"])
    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=80), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_notifications_user_id_users", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_notifications"),
    )
    op.create_index("ix_notifications_user_read", "notifications", ["user_id", "read_at"])
    op.create_table(
        "processing_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("batch_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("document_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("requested_by_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("job_type", sa.String(length=13), nullable=False),
        sa.Column("status", sa.String(length=14), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=160), nullable=True),
        sa.Column("model_versions", sa.JSON(), nullable=False),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("progress >= 0 AND progress <= 100", name="ck_processing_jobs_progress_range"),
        sa.CheckConstraint("job_type IN ('memory_import', 'page_search')", name="ck_processing_jobs_job_type"),
        sa.CheckConstraint("status IN ('queued', 'running', 'succeeded', 'not_recognized', 'failed', 'cancelled')", name="ck_processing_jobs_job_status"),
        sa.ForeignKeyConstraint(["batch_id"], ["import_batches.id"], name="fk_processing_jobs_batch_id_import_batches", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["document_id"], ["document_sources.id"], name="fk_processing_jobs_document_id_document_sources", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by_id"], ["users.id"], name="fk_processing_jobs_requested_by_id_users", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_processing_jobs"),
        sa.UniqueConstraint("idempotency_key", name="uq_processing_jobs_idempotency_key"),
    )
    op.create_index("ix_processing_jobs_document_status", "processing_jobs", ["document_id", "status"])
    op.create_index("ix_processing_jobs_batch_status", "processing_jobs", ["batch_id", "status"])
    op.create_table(
        "indexed_passages",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("memory_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("document_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("chunk_number", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["document_sources.id"], name="fk_indexed_passages_document_id_document_sources", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["memory_id"], ["memories.id"], name="fk_indexed_passages_memory_id_memories", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_indexed_passages"),
        sa.UniqueConstraint("memory_id", "document_id", "page_number", "chunk_number", name="uq_passage_source_position"),
    )
    op.create_index("ix_indexed_passages_memory_page", "indexed_passages", ["memory_id", "page_number"])
    op.create_index("ix_indexed_passages_content_hash", "indexed_passages", ["content_hash"])
    op.create_table(
        "chat_messages",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=9), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source_pages", sa.JSON(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=True),
        sa.Column("retrieval_metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("role IN ('user', 'assistant')", name="ck_chat_messages_chat_message_role"),
        sa.CheckConstraint("rating IS NULL OR (rating >= 1 AND rating <= 5)", name="ck_chat_messages_rating_range"),
        sa.ForeignKeyConstraint(["session_id"], ["chat_sessions.id"], name="fk_chat_messages_session_id_chat_sessions", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_chat_messages"),
    )
    op.create_index("ix_chat_messages_session_created", "chat_messages", ["session_id", "created_at"])
    op.create_table(
        "extraction_results",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("job_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("document_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("classification_scores", sa.JSON(), nullable=False),
        sa.Column("zones", sa.JSON(), nullable=False),
        sa.Column("fields_raw", sa.JSON(), nullable=False),
        sa.Column("fields_normalized", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["document_sources.id"], name="fk_extraction_results_document_id_document_sources", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["processing_jobs.id"], name="fk_extraction_results_job_id_processing_jobs", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_extraction_results"),
        sa.UniqueConstraint("job_id", name="uq_extraction_results_job_id"),
    )
    op.create_table(
        "passage_embeddings",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("passage_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("model_name", sa.String(length=160), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column("vector", Vector().with_variant(sa.JSON(), "sqlite"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("dimensions > 0", name="ck_passage_embeddings_embedding_dimensions_positive"),
        sa.ForeignKeyConstraint(["passage_id"], ["indexed_passages.id"], name="fk_passage_embeddings_passage_id_indexed_passages", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_passage_embeddings"),
        sa.UniqueConstraint("passage_id", "model_name", name="uq_passage_embedding_model"),
    )
    op.create_index("ix_passage_embeddings_model_dimension", "passage_embeddings", ["model_name", "dimensions"])


def downgrade() -> None:
    """Remove the bootstrap tables while retaining the shared pgvector extension."""
    op.drop_index("ix_passage_embeddings_model_dimension", table_name="passage_embeddings")
    op.drop_table("passage_embeddings")
    op.drop_table("extraction_results")
    op.drop_index("ix_chat_messages_session_created", table_name="chat_messages")
    op.drop_table("chat_messages")
    op.drop_index("ix_indexed_passages_content_hash", table_name="indexed_passages")
    op.drop_index("ix_indexed_passages_memory_page", table_name="indexed_passages")
    op.drop_table("indexed_passages")
    op.drop_index("ix_processing_jobs_document_status", table_name="processing_jobs")
    op.drop_index("ix_processing_jobs_batch_status", table_name="processing_jobs")
    op.drop_table("processing_jobs")
    op.drop_index("ix_import_batches_creator_status", table_name="import_batches")
    op.drop_table("import_batches")
    op.drop_index("ix_notifications_user_read", table_name="notifications")
    op.drop_table("notifications")
    op.drop_index("ix_audit_logs_created_action", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index("ix_chat_sessions_user_memory", table_name="chat_sessions")
    op.drop_table("chat_sessions")
    op.drop_index("ix_document_sources_memory", table_name="document_sources")
    op.drop_index("ix_document_sources_sha256", table_name="document_sources")
    op.drop_table("document_sources")
    op.drop_index("ix_memory_participants_person", table_name="memory_participants")
    op.drop_table("memory_participants")
    op.drop_index("ix_user_roles_role_active", table_name="user_roles")
    op.drop_table("user_roles")
    op.drop_index("ix_memories_publication_access", table_name="memories")
    op.drop_index("ix_memories_year_program", table_name="memories")
    op.drop_table("memories")
    op.drop_index("ix_users_account_status", table_name="users")
    op.drop_index("uq_users_email_ci", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
    op.drop_index("ix_people_normalized_name", table_name="people")
    op.drop_table("people")
    op.drop_table("programs")
    op.drop_table("roles")
