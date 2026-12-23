"""Index des requêtes fréquentes (contre-audit, MED-13).

Revision ID: 0004_audit_indexes
Revises: 0003_catalog_missing_fields
Create Date: 2026-12-23
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004_audit_indexes"
down_revision: str | Sequence[str] | None = "0003_catalog_missing_fields"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Recherche d'un PDF déjà indexé pour une fiche (déduplication à l'envoi).
    op.create_index(
        "ix_document_sources_memory_kind_status", "document_sources", ["memory_id", "kind", "status"]
    )
    # Purge des PDF rejetés (statut puis ancienneté).
    op.create_index("ix_document_sources_status_updated", "document_sources", ["status", "updated_at"])
    # Reprise des jobs RUNNING périmés.
    op.create_index("ix_processing_jobs_status_started", "processing_jobs", ["status", "started_at"])
    # Remplacement des passages d'un document : DELETE ... WHERE document_id = ...
    op.create_index("ix_indexed_passages_document", "indexed_passages", ["document_id"])
    # Liste des conversations d'un lecteur sur une fiche, la plus récente d'abord.
    op.drop_index("ix_chat_sessions_user_memory", table_name="chat_sessions")
    op.create_index(
        "ix_chat_sessions_user_memory_updated", "chat_sessions", ["user_id", "memory_id", "updated_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_chat_sessions_user_memory_updated", table_name="chat_sessions")
    op.create_index("ix_chat_sessions_user_memory", "chat_sessions", ["user_id", "memory_id"])
    op.drop_index("ix_indexed_passages_document", table_name="indexed_passages")
    op.drop_index("ix_processing_jobs_status_started", table_name="processing_jobs")
    op.drop_index("ix_document_sources_status_updated", table_name="document_sources")
    op.drop_index("ix_document_sources_memory_kind_status", table_name="document_sources")
