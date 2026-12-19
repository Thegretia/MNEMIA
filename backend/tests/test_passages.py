import pytest
from sqlalchemy import func, select

from backend.db.models.catalog import IndexedPassage, PassageEmbedding
from backend.domain.enums import AccessLevel, PublicationStatus, ReviewStatus
from backend.services.embeddings import HashingEmbeddingProvider
from backend.services.passage_indexing import (
    SourceDocumentError,
    get_index_status,
    index_memory,
    purge_passages,
    resolve_storage_path,
)
from backend.services.passages import (
    PassageNotAllowed,
    build_passages,
    normalize_text,
    replace_passages,
    split_into_chunks,
)
from backend.tests.semantic_helpers import make_memory

PROVIDER = HashingEmbeddingProvider(64)


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


def test_normalize_text_joins_hyphenated_words_and_collapses_spaces():
    assert normalize_text("inter-\nnational   \n\n  test\x00") == "international test"


def test_long_text_is_split_into_bounded_overlapping_chunks():
    sentences = [f"Phrase numéro {i} du chapitre." for i in range(80)]
    chunks = split_into_chunks(" ".join(sentences), max_chars=200)

    assert len(chunks) > 3
    assert all(len(chunk) <= 200 for chunk in chunks)
    assert chunks[0].split(". ")[-1] in chunks[1]        # recouvrement d'une phrase


def test_empty_pages_produce_no_passage_and_page_numbers_are_kept():
    drafts = build_passages([(1, "   "), (2, "Un texte."), (5, "Autre texte.")])
    assert [(d.page_number, d.chunk_number) for d in drafts] == [(2, 0), (5, 0)]
    assert len({d.content_hash for d in drafts}) == 2


def test_only_approved_and_published_memories_can_be_indexed(session):
    for kwargs in (
        {"publication": PublicationStatus.NEEDS_REVIEW, "review": ReviewStatus.NOT_REVIEWED},
        {"publication": PublicationStatus.UNPUBLISHED},
        {"publication": PublicationStatus.ARCHIVED},
    ):
        memory = make_memory(session, "Refusé", **kwargs)
        with pytest.raises(PassageNotAllowed):
            replace_passages(session, memory, [(1, "texte")])
    assert count(session, IndexedPassage) == 0


def test_indexing_is_idempotent_and_replaces_old_passages(session):
    memory = make_memory(session, "Hydrologie")
    index_memory(session, memory, [(1, "Premier texte."), (2, "Second texte.")], PROVIDER)
    session.commit()
    index_memory(session, memory, [(1, "Texte révisé.")], PROVIDER)
    session.commit()

    assert count(session, IndexedPassage) == 1
    assert count(session, PassageEmbedding) == 1
    status = get_index_status(session, memory, PROVIDER)
    assert (status.passages, status.embedded, status.indexable) == (1, 1, True)


def test_embeddings_are_recorded_with_model_name_and_dimensions(session):
    memory = make_memory(session, "Hydrologie")
    report = index_memory(session, memory, [(3, "Bilan hydrique du bassin.")], PROVIDER)
    session.commit()

    embedding = session.scalars(select(PassageEmbedding)).one()
    assert report.passages == report.embedded == 1
    assert embedding.model_name == PROVIDER.model_name
    assert embedding.dimensions == len(embedding.vector) == 64


def test_purge_removes_passages_and_embeddings(session):
    memory = make_memory(session, "Hydrologie")
    index_memory(session, memory, [(1, "Texte.")], PROVIDER)
    session.commit()

    assert purge_passages(session, memory) == 1
    session.commit()
    assert count(session, IndexedPassage) == 0
    assert count(session, PassageEmbedding) == 0


def test_storage_path_cannot_escape_the_storage_root(settings, tmp_path):
    settings.storage_root = tmp_path
    assert resolve_storage_path(settings, "a/b.pdf") == (tmp_path / "a" / "b.pdf").resolve()
    for bad in ("../secret.pdf", "/etc/passwd", "a/../../x.pdf"):
        with pytest.raises(SourceDocumentError):
            resolve_storage_path(settings, bad)
