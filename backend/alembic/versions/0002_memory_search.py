"""Full-text search column and index on memories (PostgreSQL only).

Revision ID: 0002_memory_search
Revises: 0002_reference_lists

Note : deux révisions portent le préfixe « 0002 » (0002_reference_lists puis 0002_memory_search). Les identifiants
de révision sont déjà enregistrés dans les bases : ils ne doivent plus être renommés.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_memory_search"
down_revision: str | None = "0002_reference_lists"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Le plein texte est une fonction PostgreSQL : sans effet sur SQLite (tests rapides).
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
    op.execute("CREATE TEXT SEARCH CONFIGURATION mnemia_fr (COPY = french)")
    op.execute(
        "ALTER TEXT SEARCH CONFIGURATION mnemia_fr ALTER MAPPING FOR "
        "asciiword, asciihword, hword_asciipart, word, hword, hword_part "
        "WITH unaccent, french_stem"
    )
    op.execute(
        "ALTER TABLE memories ADD COLUMN search_vector tsvector GENERATED ALWAYS AS ("
        "setweight(to_tsvector('mnemia_fr'::regconfig, coalesce(theme, '')), 'A') || "
        "setweight(to_tsvector('mnemia_fr'::regconfig, coalesce(abstract, '')), 'B')) STORED"
    )
    op.execute("CREATE INDEX ix_memories_search_vector ON memories USING gin (search_vector)")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("DROP INDEX IF EXISTS ix_memories_search_vector")
    op.execute("ALTER TABLE memories DROP COLUMN IF EXISTS search_vector")
    op.execute("DROP TEXT SEARCH CONFIGURATION IF EXISTS mnemia_fr")
    # L'extension unaccent est conservée : d'autres objets peuvent en dépendre.
