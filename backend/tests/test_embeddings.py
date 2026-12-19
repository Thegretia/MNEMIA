import math

import pytest

from backend.services.embeddings import (
    EmbeddingError,
    HashingEmbeddingProvider,
    check_vectors,
    cosine_similarity,
    get_embedding_provider,
)


def test_hashing_embeddings_are_deterministic_and_unit_length():
    provider = HashingEmbeddingProvider(64)
    first = provider.embed_query("Détection des fraudes bancaires")
    second = provider.embed_documents(["Détection des fraudes bancaires"])[0]

    assert first == second
    assert len(first) == provider.dimensions == 64
    assert math.isclose(math.sqrt(sum(v * v for v in first)), 1.0, rel_tol=1e-9)


def test_hashing_ignores_accents_and_case():
    provider = HashingEmbeddingProvider(128)
    a = provider.embed_query("Mémoire sur l'IRRIGATION")
    b = provider.embed_query("memoire sur l'irrigation")
    assert cosine_similarity(a, b) == pytest.approx(1.0)


def test_related_text_scores_higher_than_unrelated_text():
    provider = HashingEmbeddingProvider(256)
    query = provider.embed_query("irrigation du cacao")
    close = provider.embed_documents(["L'irrigation du cacao au Cameroun"])[0]
    far = provider.embed_documents(["Réseaux de neurones convolutifs"])[0]
    assert cosine_similarity(query, close) > cosine_similarity(query, far)


def test_empty_text_gives_a_zero_vector():
    vector = HashingEmbeddingProvider(32).embed_query("   ")
    assert not any(vector)


def test_check_vectors_rejects_wrong_size_and_non_finite_values():
    with pytest.raises(EmbeddingError):
        check_vectors([[0.1, 0.2]], 3)
    with pytest.raises(EmbeddingError):
        check_vectors([[float("nan"), 0.0, 0.0]], 3)
    check_vectors([[0.1, 0.2, 0.3]], 3)


def test_provider_is_chosen_by_environment(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "hashing")
    monkeypatch.setenv("EMBEDDING_HASHING_DIMENSIONS", "48")
    assert get_embedding_provider().dimensions == 48

    monkeypatch.setenv("EMBEDDING_PROVIDER", "inconnu")
    with pytest.raises(EmbeddingError):
        get_embedding_provider()
