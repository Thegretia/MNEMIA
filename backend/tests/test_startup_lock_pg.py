"""LOW-10 : le démarrage (migrations + seeding) attend le verrou PostgreSQL pris par un autre conteneur."""

import threading
import time

from sqlalchemy import text

from backend.core.config import get_settings
from backend.db import startup


def test_startup_waits_for_the_advisory_lock(pg_engine, pg_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", pg_url)
    monkeypatch.setenv("SEED_SUPERADMIN_EMAIL", "root@example.org")
    monkeypatch.setenv("SEED_SUPERADMIN_PASSWORD", "Une-Phrase-Secrete-2026!")
    get_settings.cache_clear()
    finished = threading.Event()

    def boot():
        startup.run_startup("backend/alembic.ini", seed=False)
        finished.set()

    try:
        with pg_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as other_container:
            other_container.execute(text("SELECT pg_advisory_lock(:id)"), {"id": startup.STARTUP_LOCK_ID})
            thread = threading.Thread(target=boot, daemon=True)
            thread.start()
            time.sleep(1.5)
            assert not finished.is_set(), "le démarrage aurait dû attendre l'autre conteneur"
            other_container.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": startup.STARTUP_LOCK_ID})
        thread.join(timeout=30)
        assert finished.is_set()
        with pg_engine.connect() as connection:
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0004_audit_indexes"
    finally:
        get_settings.cache_clear()
