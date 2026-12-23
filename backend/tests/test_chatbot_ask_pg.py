"""HIGH-1 sur PostgreSQL réel : ask_memory fonctionne de bout en bout sans transaction ouverte pendant le LLM."""


import pytest
from sqlalchemy import select

from backend.core.config import Settings
from backend.db.models.assistant import ChatMessage, ChatSession
from backend.db.models.catalog import IndexedPassage, PassageEmbedding
from backend.db.models.ingestion import DocumentSource
from backend.domain.enums import ChatMessageRole, DocumentKind, DocumentStatus
from backend.services.chatbot import rag
from backend.tests.search_factories import make_memory, make_user

VECTOR = [1.0, 0.0, 0.0]


@pytest.fixture
def settings_pg() -> Settings:
    return Settings(
        app_env="test",
        jwt_secret_key="unit-test-secret-not-used-outside-the-test-suite-2026",
        embedding_provider="fastembed",
        chat_provider="groq",
    )


@pytest.fixture
def indexed_memory(pg_session, settings_pg):
    staff = make_user(pg_session, ("admin_staff",))
    reader = make_user(pg_session, ("student",))
    memory = make_memory(pg_session, theme="Un mémoire indexé", pdf=True, uploader=staff)
    document = pg_session.scalar(select(DocumentSource).where(DocumentSource.memory_id == memory.id))
    document.kind, document.status = DocumentKind.MEMORY_PDF, DocumentStatus.READY
    passage = IndexedPassage(
        memory_id=memory.id, document_id=document.id, page_number=3, chunk_number=0,
        content="La méthode retenue est la validation croisée.", content_hash="a" * 64,
    )
    pg_session.add(passage)
    pg_session.flush()
    pg_session.add(
        PassageEmbedding(passage_id=passage.id, model_name=settings_pg.active_index_profile, dimensions=3, vector=VECTOR)
    )
    pg_session.commit()
    return memory, reader


def test_ask_memory_end_to_end_releases_the_transaction_before_the_llm(pg_session, settings_pg, indexed_memory, monkeypatch):
    memory, reader = indexed_memory
    during_llm: dict[str, bool] = {}

    class FakeEmbedding:
        def token_count(self, _text):
            return 4

        def embed(self, _texts):
            during_llm.setdefault("in_transaction_at_embed", pg_session.in_transaction())
            return [VECTOR]

    class FakeChat:
        def complete(self, messages, **_kwargs):
            during_llm["in_transaction_at_llm"] = pg_session.in_transaction()
            during_llm["excerpt_in_user_message"] = "validation croisée" in messages[-1]["content"]
            during_llm["excerpt_in_system_message"] = "validation croisée" in messages[0]["content"]
            return "La méthode est la validation croisée [S1].", {}

    monkeypatch.setattr(rag, "get_embedding_provider", lambda _s: FakeEmbedding())
    monkeypatch.setattr(rag, "get_chat_provider", lambda _s: FakeChat())

    chat_session, answer, sources, _model = rag.ask_memory(
        pg_session, reader, memory, "Quelle méthode est retenue ?", None, settings_pg
    )
    assert during_llm == {
        "in_transaction_at_embed": False,
        "in_transaction_at_llm": False,
        "excerpt_in_user_message": True,
        "excerpt_in_system_message": False,
    }
    assert "[p. 3]" in answer.content and sources[0].page_number == 3

    stored = pg_session.scalars(
        select(ChatMessage).where(ChatMessage.session_id == chat_session.id).order_by(ChatMessage.created_at)
    ).all()
    assert [m.role for m in stored] == [ChatMessageRole.USER, ChatMessageRole.ASSISTANT]

    # Seconde question dans la même conversation : l'historique revient dans l'ordre question puis réponse.
    follow_up_session, _answer, _sources, _model = rag.ask_memory(
        pg_session, reader, memory, "Pourquoi celle-là ?", chat_session.id, settings_pg
    )
    assert follow_up_session.id == chat_session.id
    roles = [m.role for m in pg_session.scalars(
        select(ChatMessage).where(ChatMessage.session_id == chat_session.id).order_by(ChatMessage.created_at)
    )]
    assert roles == [ChatMessageRole.USER, ChatMessageRole.ASSISTANT] * 2
    assert pg_session.scalar(select(ChatSession).where(ChatSession.id == chat_session.id)).title == "Quelle méthode est retenue ?"


def test_ask_memory_without_relevant_passage_still_creates_nothing_half_written(pg_session, settings_pg, indexed_memory, monkeypatch):
    memory, reader = indexed_memory

    class FakeEmbedding:
        def token_count(self, _text):
            return 4

        def embed(self, _texts):
            return [[0.0, 1.0, 0.0]]  # orthogonal au passage : similarité nulle, sous le seuil

    monkeypatch.setattr(rag, "get_embedding_provider", lambda _s: FakeEmbedding())
    monkeypatch.setattr(rag, "get_chat_provider", lambda _s: pytest.fail("le LLM ne doit pas être appelé sans passage"))
    chat_session, answer, sources, _model = rag.ask_memory(
        pg_session, reader, memory, "Question hors sujet", None, settings_pg
    )
    assert sources == [] and "ne trouve pas" in answer.content
    assert pg_session.scalar(select(ChatSession).where(ChatSession.id == chat_session.id)) is not None
