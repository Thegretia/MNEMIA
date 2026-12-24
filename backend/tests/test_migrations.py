from alembic import command
from backend.tests.conftest import run_alembic


def test_initial_migration_matches_the_current_orm_metadata(tmp_path):
    database_path = tmp_path / "migration-check.sqlite3"
    url = f"sqlite+pysqlite:///{database_path}"
    run_alembic(url, command.upgrade, "head")
    run_alembic(url, command.check)
    run_alembic(url, command.downgrade, "base")
