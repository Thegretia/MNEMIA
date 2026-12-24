"""Track source upload metadata separately from the normalized PDF."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_import_source_metadata"
down_revision: Union[str, None] = "0004_axis1_document_ids"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "document_sources", sa.Column("source_filename", sa.String(length=255), nullable=True)
    )
    op.add_column(
        "document_sources", sa.Column("source_media_type", sa.String(length=120), nullable=True)
    )
    op.add_column(
        "document_sources", sa.Column("source_size_bytes", sa.BigInteger(), nullable=True)
    )
    op.add_column(
        "document_sources", sa.Column("source_sha256", sa.String(length=64), nullable=True)
    )
    op.create_check_constraint(
        "ck_document_sources_source_file_size_limit",
        "document_sources",
        "source_size_bytes IS NULL OR (source_size_bytes >= 0 AND source_size_bytes <= 52428800)",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_document_sources_source_file_size_limit", "document_sources", type_="check"
    )
    op.drop_column("document_sources", "source_sha256")
    op.drop_column("document_sources", "source_size_bytes")
    op.drop_column("document_sources", "source_media_type")
    op.drop_column("document_sources", "source_filename")
