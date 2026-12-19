"""Versionnement des documents stockés (remplacement d'un PDF).

Revision ID: 0004_document_versions
Revises: 0003_catalog_missing_fields
Create Date: 2026-12-18
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0004_document_versions"
down_revision: str | Sequence[str] | None = "0003_catalog_missing_fields"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # batch_alter_table : ALTER TABLE direct sous PostgreSQL, recopie de table sous SQLite.
    with op.batch_alter_table("document_sources") as batch:
        batch.add_column(sa.Column("version", sa.Integer(), server_default="1", nullable=False))
        batch.add_column(sa.Column("replaces_id", sa.Uuid(as_uuid=True), nullable=True))
        batch.create_foreign_key(
            "fk_document_sources_replaces_id_document_sources",
            "document_sources",
            ["replaces_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_check_constraint("ck_document_sources_version_positive", "version >= 1")
        batch.create_index("ix_document_sources_replaces", ["replaces_id"])


def downgrade() -> None:
    with op.batch_alter_table("document_sources") as batch:
        batch.drop_index("ix_document_sources_replaces")
        batch.drop_constraint("ck_document_sources_version_positive", type_="check")
        batch.drop_constraint("fk_document_sources_replaces_id_document_sources", type_="foreignkey")
        batch.drop_column("replaces_id")
        batch.drop_column("version")
