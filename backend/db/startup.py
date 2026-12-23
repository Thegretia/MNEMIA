"""Démarrage : migrations puis seeding, sous un verrou PostgreSQL commun (LOW-10).

Avec plusieurs réplicas, deux conteneurs qui démarrent ensemble ne doivent pas exécuter les migrations
en même temps. Le verrou ``pg_advisory_lock`` est pris sur une connexion à part ; le second conteneur attend
la fin du premier, constate que la base est à jour et continue. Sans PostgreSQL (SQLite local), pas de verrou.
"""

from __future__ import annotations

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from backend.core.config import get_settings
from backend.db.seed import run_seed

# Identifiant arbitraire mais fixe du verrou « démarrage MNEMIA ».
STARTUP_LOCK_ID = 7_243_001


def run_startup(alembic_ini: str = "/app/backend/alembic.ini", *, seed: bool = True) -> None:
    settings = get_settings()
    url = settings.sqlalchemy_migration_database_url
    is_postgres = make_url(url).get_backend_name() == "postgresql"
    lock_engine = create_engine(url, isolation_level="AUTOCOMMIT") if is_postgres else None
    lock_connection = lock_engine.connect() if lock_engine is not None else None
    try:
        if lock_connection is not None:
            lock_connection.execute(text("SELECT pg_advisory_lock(:id)"), {"id": STARTUP_LOCK_ID})
        print("Application des migrations Alembic...", flush=True)
        command.upgrade(Config(alembic_ini), "head")
        if seed:
            print("Création/vérification des rôles et du super administrateur...", flush=True)
            run_seed()
    finally:
        if lock_connection is not None:
            lock_connection.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": STARTUP_LOCK_ID})
            lock_connection.close()
        if lock_engine is not None:
            lock_engine.dispose()


if __name__ == "__main__":
    run_startup()
