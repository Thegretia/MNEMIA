"""Allow a missing theme on unpublished memories and realign normalized names.

Revision ID: 0003_catalog_missing_fields
Revises: 0002_memory_search
Create Date: 2026-12-17
"""

from collections.abc import Sequence
import re
import unicodedata

from alembic import op
import sqlalchemy as sa


revision: str = "0003_catalog_missing_fields"
down_revision: str | Sequence[str] | None = "0002_memory_search"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CONSTRAINT = "ck_memories_published_requires_theme"

# Copie figée de backend.domain.text.normalize_text : une migration ne doit pas changer de
# résultat si la fonction évolue.
_ELISION = re.compile(r"(?<!\w)(?:qu|[ldjnsmct])'(?=\w)")
_SEPARATORS = re.compile(r"(?:[^\w+#]|_)+")


def _normalize(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).casefold()
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u02bc", "'")
    text = text.replace("\u0153", "oe")
    text = _ELISION.sub("", text)
    decomposed = unicodedata.normalize("NFD", text)
    text = "".join(char for char in decomposed if not unicodedata.combining(char))
    return _SEPARATORS.sub(" ", text).strip()


def _realign_names() -> None:
    people = sa.table(
        "people",
        sa.column("id", sa.Uuid(as_uuid=True)),
        sa.column("full_name", sa.String()),
        sa.column("normalized_name", sa.String()),
    )
    connection = op.get_bind()
    rows = connection.execute(sa.select(people.c.id, people.c.full_name, people.c.normalized_name))
    for person_id, full_name, current in rows.all():
        expected = _normalize(full_name)[:180]
        if expected and expected != current:
            connection.execute(
                people.update().where(people.c.id == person_id).values(normalized_name=expected)
            )


def upgrade() -> None:
    # Sous SQLite (tests), la table est recréée ; sous PostgreSQL, ce sont de simples ALTER.
    with op.batch_alter_table("memories") as batch:
        batch.alter_column("theme", existing_type=sa.Text(), nullable=True)
        batch.create_check_constraint(
            op.f(CONSTRAINT), "publication_status != 'published' OR theme IS NOT NULL"
        )
    _realign_names()


def downgrade() -> None:
    # L'ancien schéma interdit NULL : un thème manquant redevient une chaîne vide.
    op.execute("UPDATE memories SET theme = '' WHERE theme IS NULL")
    with op.batch_alter_table("memories") as batch:
        batch.drop_constraint(op.f(CONSTRAINT), type_="check")
        batch.alter_column("theme", existing_type=sa.Text(), nullable=False)
