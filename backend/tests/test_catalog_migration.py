"""Migration 0003 sur une base contenant déjà des données."""

from __future__ import annotations

from uuid import uuid4

from alembic import command
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from backend.tests.conftest import run_alembic

PREVIOUS = "0002_memory_search"


def check_migration(url: str, engine) -> None:
    person, memory = uuid4().hex, uuid4().hex
    run_alembic(url, command.downgrade, PREVIOUS)
    with engine.begin() as db:
        db.execute(
            text("INSERT INTO people (id, full_name, normalized_name) VALUES (:id, :name, :old)"),
            {"id": person, "name": "NANA Jean-Paul", "old": "nana jean-paul"},
        )
        db.execute(
            text(
                "INSERT INTO memories (id, theme, publication_status, access_level, review_status) "
                "VALUES (:id, 'Conservé', 'published', 'normal', 'approved')"
            ),
            {"id": memory},
        )

    run_alembic(url, command.upgrade, "head")
    with engine.connect() as db:
        assert db.scalar(text("SELECT normalized_name FROM people")) == "nana jean paul"
        assert db.scalar(text("SELECT theme FROM memories")) == "Conservé"
    with pytest.raises(IntegrityError), engine.begin() as db:
        db.execute(text("UPDATE memories SET theme = NULL"))
    with engine.begin() as db:
        db.execute(text("UPDATE memories SET theme = NULL, publication_status = 'needs_review'"))

    run_alembic(url, command.downgrade, PREVIOUS)
    with engine.connect() as db:
        assert db.scalar(text("SELECT theme FROM memories")) == ""
    run_alembic(url, command.upgrade, "head")


def test_migration_keeps_data_on_sqlite(tmp_path):
    url = f"sqlite+pysqlite:///{tmp_path / 'catalog.sqlite3'}"
    run_alembic(url, command.upgrade, "head")
    engine = create_engine(url)
    try:
        check_migration(url, engine)
    finally:
        engine.dispose()


def test_migration_keeps_data_on_postgres(pg_url, pg_engine, pg_session):
    check_migration(pg_url, pg_engine)
