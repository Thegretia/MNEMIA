from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from backend.core.config import get_settings
from backend.db.base import Base
import backend.db.models  # noqa: F401 - registers every model with Base.metadata


config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
config.set_main_option(
    "sqlalchemy.url", settings.sqlalchemy_migration_database_url.replace("%", "%%")
)
target_metadata = Base.metadata

# Objets créés par la migration 0002 et volontairement absents de l'ORM (la colonne
# générée n'existe pas sous SQLite). Sans ce filtre, `alembic check` proposerait de les supprimer.
SEARCH_OBJECTS = {"search_vector", "ix_memories_search_vector"}


def include_object(obj, name, type_, reflected, compare_to) -> bool:
    return not (reflected and compare_to is None and name in SEARCH_OBJECTS)


def run_migrations_offline() -> None:
    context.configure(
        url=settings.sqlalchemy_migration_database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            include_object=include_object,
            render_as_batch=connection.dialect.name == "sqlite",
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
