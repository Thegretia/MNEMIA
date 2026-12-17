"""Migration 0002 : SQLite ne reçoit rien, PostgreSQL reçoit colonne, index et configuration."""

import uuid

import pytest
from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import text

from backend.tests.conftest import alembic_config, run_alembic


def test_there_is_a_single_alembic_head():
    heads = ScriptDirectory.from_config(alembic_config()).get_heads()
    assert heads == ["0002_memory_search"]


def test_search_objects_are_not_created_on_sqlite(engine):
    with engine.connect() as connection:
        columns = {row[1] for row in connection.execute(text("PRAGMA table_info(memories)"))}
    assert "search_vector" not in columns


def _insert_memory(session, theme, abstract=None):
    memory_id = uuid.uuid4()
    session.execute(
        text(
            "INSERT INTO memories (id, theme, abstract, publication_status, access_level, review_status) "
            "VALUES (:id, :theme, :abstract, 'needs_review', 'normal', 'not_reviewed')"
        ),
        {"id": memory_id, "theme": theme, "abstract": abstract},
    )
    session.commit()
    return memory_id


def test_postgres_upgrade_check_downgrade_upgrade(pg_engine, pg_url):
    run_alembic(pg_url, command.check)  # le filtre include_object masque colonne et index de recherche

    run_alembic(pg_url, command.downgrade, "0001_initial")
    with pg_engine.connect() as connection:
        assert connection.scalar(
            text(
                "SELECT count(*) FROM information_schema.columns "
                "WHERE table_name = 'memories' AND column_name = 'search_vector'"
            )
        ) == 0
        assert connection.scalar(text("SELECT count(*) FROM pg_ts_config WHERE cfgname = 'mnemia_fr'")) == 0
        # L'extension est conservée au retour arrière.
        assert connection.scalar(text("SELECT count(*) FROM pg_extension WHERE extname = 'unaccent'")) == 1

    run_alembic(pg_url, command.upgrade, "head")
    run_alembic(pg_url, command.check)
    with pg_engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM pg_ts_config WHERE cfgname = 'mnemia_fr'")) == 1


def test_search_vector_is_recomputed_when_theme_changes(pg_session):
    memory_id = _insert_memory(pg_session, "Détection de fissures", "Béton armé")
    before = pg_session.scalar(
        text("SELECT search_vector::text FROM memories WHERE id = :id"), {"id": memory_id}
    )
    assert "detect" in before and "fissur" in before and "beton" in before

    pg_session.execute(
        text("UPDATE memories SET theme = 'Prévision de la mortalité' WHERE id = :id"), {"id": memory_id}
    )
    pg_session.commit()
    after = pg_session.scalar(
        text("SELECT search_vector::text FROM memories WHERE id = :id"), {"id": memory_id}
    )
    assert "mortalit" in after and "fissur" not in after


@pytest.mark.parametrize(
    ("stored", "searched"),
    [("Détection de fissures", "detection"), ("fissures", "fissure"), ("Béton", "BETON")],
)
def test_accents_and_inflections_match(pg_session, stored, searched):
    memory_id = _insert_memory(pg_session, stored)
    found = pg_session.scalar(
        text(
            "SELECT id FROM memories WHERE search_vector @@ plainto_tsquery('mnemia_fr', :q) AND id = :id"
        ),
        {"q": searched, "id": memory_id},
    )
    assert found == memory_id


def test_theme_weighs_more_than_abstract(pg_session):
    theme_id = _insert_memory(pg_session, "Fissures", "Autre sujet")
    abstract_id = _insert_memory(pg_session, "Autre sujet", "Fissures")
    rows = pg_session.execute(
        text(
            "SELECT id FROM memories WHERE search_vector @@ plainto_tsquery('mnemia_fr', 'fissures') "
            "ORDER BY ts_rank_cd(search_vector, plainto_tsquery('mnemia_fr', 'fissures')) DESC"
        )
    ).scalars().all()
    assert rows == [theme_id, abstract_id]


def test_gin_index_is_usable(pg_session):
    for index in range(30):
        _insert_memory(pg_session, f"Sujet numéro {index}", "Résumé banal")
    pg_session.execute(text("SET enable_seqscan = off"))
    plan = "\n".join(
        pg_session.execute(
            text(
                "EXPLAIN SELECT id FROM memories "
                "WHERE search_vector @@ plainto_tsquery('mnemia_fr', 'sujet')"
            )
        ).scalars()
    )
    pg_session.execute(text("RESET enable_seqscan"))
    assert "ix_memories_search_vector" in plan, plan
