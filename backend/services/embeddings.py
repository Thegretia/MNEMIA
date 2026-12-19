from __future__ import annotations

import hashlib
import logging
import math
import os
import re
import unicodedata
from functools import lru_cache
from typing import Protocol, Sequence

logger = logging.getLogger(__name__)

# Multilingual model with good French support; Sentence Transformers is optional at runtime.
DEFAULT_SENTENCE_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DEFAULT_HASHING_DIMENSIONS = 384
EMBED_BATCH_SIZE = 32
_TOKEN = re.compile(r"\w+", re.UNICODE)


class EmbeddingError(RuntimeError):
    """Raised when an embedding provider cannot produce valid vectors."""


class EmbeddingProvider(Protocol):
    model_name: str
    dimensions: int

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


def _normalize(vector: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(float(value) ** 2 for value in vector))
    return [float(value) / norm for value in vector] if norm else [0.0 for _ in vector]


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


class HashingEmbeddingProvider:
    """Deterministic lightweight fallback for tests/development, not true semantic AI."""

    def __init__(self, dimensions: int = DEFAULT_HASHING_DIMENSIONS) -> None:
        if dimensions < 8:
            raise ValueError("La dimension doit Ãªtre au moins Ã©gale Ã  8.")
        self.dimensions = dimensions
        self.model_name = f"hashing-v1-{dimensions}"

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for token in _TOKEN.findall(_fold(text)):
            if len(token) < 2:
                continue
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            value = int.from_bytes(digest, "big")
            vector[value % self.dimensions] += 1.0 if (value >> 63) & 1 else -1.0
        return _normalize(vector)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class SentenceTransformerProvider:
    """Multilingual dense embeddings suitable for French semantic retrieval."""

    def __init__(self, model_name: str = DEFAULT_SENTENCE_MODEL) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise EmbeddingError(
                "Installez sentence-transformers pour activer la recherche sÃ©mantique rÃ©elle."
            ) from exc
        try:
            self._model = SentenceTransformer(model_name)
            dimension = self._model.get_sentence_embedding_dimension()
            if not dimension:
                raise ValueError("Dimension du modÃ¨le inconnue.")
            self.dimensions = int(dimension)
            self.model_name = model_name
        except Exception as exc:
            raise EmbeddingError(f"Impossible de charger le modÃ¨le Â« {model_name} Â».") from exc

    def _encode(self, texts: Sequence[str]) -> list[list[float]]:
        try:
            matrix = self._model.encode(
                list(texts), batch_size=EMBED_BATCH_SIZE,
                normalize_embeddings=True, show_progress_bar=False,
            )
            return [[float(value) for value in row] for row in matrix]
        except Exception as exc:
            raise EmbeddingError("Ã‰chec du calcul des embeddings.") from exc

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return self._encode(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._encode([text])[0]


def _sentence_transformers_available() -> bool:
    try:
        import sentence_transformers  # noqa: F401
        return True
    except ImportError:
        return False


@lru_cache(maxsize=8)
def _build_provider(provider: str, model: str, hashing_dimensions: int) -> EmbeddingProvider:
    if provider == "hashing":
        return HashingEmbeddingProvider(hashing_dimensions)
    if provider == "sentence-transformers":
        return SentenceTransformerProvider(model)
    if provider == "auto":
        if _sentence_transformers_available():
            return SentenceTransformerProvider(model)
        logger.warning("sentence-transformers absent : utilisation du fallback hashing (non sÃ©mantique).")
        return HashingEmbeddingProvider(hashing_dimensions)
    raise EmbeddingError(f"Fournisseur d'embeddings inconnu : {provider}")


def get_embedding_provider() -> EmbeddingProvider:
    provider = os.environ.get("EMBEDDING_PROVIDER", "sentence-transformers").strip().casefold()
    model = os.environ.get("EMBEDDING_MODEL", DEFAULT_SENTENCE_MODEL).strip()
    try:
        dimensions = int(os.environ.get("EMBEDDING_HASHING_DIMENSIONS", DEFAULT_HASHING_DIMENSIONS))
    except ValueError as exc:
        raise EmbeddingError("EMBEDDING_HASHING_DIMENSIONS doit Ãªtre un entier.") from exc
    return _build_provider(provider, model, dimensions)


def check_vectors(vectors: Sequence[Sequence[float]], expected_dimensions: int) -> None:
    for vector in vectors:
        if len(vector) != expected_dimensions:
            raise EmbeddingError("Dimension d'embedding inattendue.")
        if not all(math.isfinite(float(value)) for value in vector):
            raise EmbeddingError("Embedding contenant des valeurs non finies.")


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0

