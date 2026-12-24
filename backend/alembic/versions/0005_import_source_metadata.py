"""Track source upload metadata separately from the normalized PDF."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_import_source_metadata"
down_revision: Union[str, None] = "0004_axis1_document_ids"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("document_sources") as batch:
        batch.add_column(sa.Column("source_filename", sa.String(length=255), nullable=True))
        batch.add_column(sa.Column("source_media_type", sa.String(length=120), nullable=True))
        batch.add_column(sa.Column("source_size_bytes", sa.BigInteger(), nullable=True))
        batch.add_column(sa.Column("source_sha256", sa.String(length=64), nullable=True))
        batch.create_check_constraint(
            "ck_document_sources_source_file_size_limit",
            "source_size_bytes IS NULL OR (source_size_bytes >= 0 AND source_size_bytes <= 52428800)",
        )


def downgrade() -> None:
    with op.batch_alter_table("document_sources") as batch:
        batch.drop_constraint("ck_document_sources_source_file_size_limit", type_="check")
        batch.drop_column("source_sha256")
        batch.drop_column("source_size_bytes")
        batch.drop_column("source_media_type")
        batch.drop_column("source_filename")
