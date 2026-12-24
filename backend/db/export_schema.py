"""Render the current ORM schema to a PostgreSQL SQL snapshot (schema only)."""

from pathlib import Path

from sqlalchemy import create_mock_engine

from backend.db.base import Base
import backend.db.models  # noqa: F401 - register all models


def export_schema(destination: Path | None = None) -> Path:
    destination = destination or Path(__file__).with_name("schema.sql")
    statements = [
        "-- Generated from SQLAlchemy metadata by python -m backend.db.export_schema.",
        "-- Schema only: it contains no application data or credentials.",
        "CREATE EXTENSION IF NOT EXISTS vector;",
        "",
    ]

    def collect(statement, *args, **kwargs) -> None:
        compiled = "\n".join(
            line.rstrip() for line in str(statement.compile(dialect=engine.dialect)).splitlines()
        ).strip()
        if compiled:
            statements.append(f"{compiled};")

    engine = create_mock_engine("postgresql+psycopg://", collect)
    Base.metadata.create_all(engine)
    destination.write_text("\n\n".join(statements) + "\n", encoding="utf-8")
    return destination


if __name__ == "__main__":
    print(f"Schéma SQL écrit dans {export_schema()}")
