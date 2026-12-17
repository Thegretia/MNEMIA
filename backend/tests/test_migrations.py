from pathlib import Path

from alembic import command
from alembic.config import Config

from backend.core.config import get_settings


def test_initial_migration_matches_the_current_orm_metadata(tmp_path: Path, monkeypatch):
    database_path = tmp_path / "migration-check.sqlite3"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{database_path}")
    get_settings.cache_clear()

    config = Config("backend/alembic.ini")
    try:
        command.upgrade(config, "head")
        command.check(config)
        command.downgrade(config, "base")
    finally:
        get_settings.cache_clear()
