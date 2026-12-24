"""Persist stable identifiers used when sending PDFs to Axe 1.

Revision ID: 0004_axis1_document_ids
Revises: 0003_catalog_missing_fields
Create Date: 2026-12-23
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0004_axis1_document_ids"
down_revision: str | Sequence[str] | None = "0003_catalog_missing_fields"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "axis1_document_identifiers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("document_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.CheckConstraint(
            "id >= 1 AND id <= 99999",
            name="ck_axis1_document_identifiers_axis1_identifier_range",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["document_sources.id"],
            name="fk_axis1_document_identifiers_document_id_document_sources",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_axis1_document_identifiers"),
        sa.UniqueConstraint("document_id", name="uq_axis1_document_identifiers_document_id"),
    )


def downgrade() -> None:
    op.drop_table("axis1_document_identifiers")
