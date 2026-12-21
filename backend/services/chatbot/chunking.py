"""Page-preserving chunks with optional model-tokenizer-aware length limits."""

from collections.abc import Callable
from dataclasses import dataclass
import hashlib


@dataclass(frozen=True)
class TextChunk:
    page_number: int
    chunk_number: int
    content: str
    content_hash: str


def _make_chunk(page_number: int, number: int, words: list[str]) -> TextChunk:
    content = " ".join(words).strip()
    digest = hashlib.sha256(f"{page_number}:{number}:{content}".encode("utf-8")).hexdigest()
    return TextChunk(page_number, number, content, digest)


def _split_word(
    word: str,
    *,
    max_chars: int,
    max_tokens: int | None,
    token_count: Callable[[str], int] | None,
) -> list[str]:
    if len(word) <= max_chars and (
        token_count is None or max_tokens is None or token_count(word) <= max_tokens
    ):
        return [word]

    parts: list[str] = []
    position = 0
    while position < len(word):
        size = min(max_chars, len(word) - position)
        while size > 1:
            fragment = word[position : position + size]
            if token_count is None or max_tokens is None or token_count(fragment) <= max_tokens:
                break
            size //= 2
        fragment = word[position : position + size]
        if token_count is not None and max_tokens is not None and token_count(fragment) > max_tokens:
            raise ValueError("Impossible de découper un segment sous la limite de tokens configurée.")
        parts.append(fragment)
        position += size
    return parts


def chunk_page_text(
    page_number: int,
    text: str,
    *,
    max_chars: int = 500,
    overlap_chars: int = 80,
    max_tokens: int | None = None,
    token_count: Callable[[str], int] | None = None,
) -> list[TextChunk]:
    if max_chars < 1 or overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError("Le chevauchement doit être positif ou nul et inférieur à la taille du passage.")
    if max_tokens is not None and max_tokens < 1:
        raise ValueError("La limite de tokens doit être supérieure à zéro.")

    words = [
        part
        for word in text.split()
        for part in _split_word(
            word,
            max_chars=max_chars,
            max_tokens=max_tokens,
            token_count=token_count,
        )
    ]
    if not words:
        return []

    chunks: list[TextChunk] = []
    current: list[str] = []

    def fits(candidate: list[str]) -> bool:
        content = " ".join(candidate)
        return len(content) <= max_chars and (
            token_count is None or max_tokens is None or token_count(content) <= max_tokens
        )

    def add_current() -> None:
        if current:
            chunks.append(_make_chunk(page_number, len(chunks), current))

    for word in words:
        candidate = [*current, word]
        if fits(candidate):
            current = candidate
            continue

        add_current()
        # Retain a small tail from the previous chunk so a fact split at its
        # boundary remains visible to semantic search. Drop it if it crowds out
        # the next word under the real model-tokenizer limit.
        overlap: list[str] = []
        overlap_size = 0
        for previous in reversed(current):
            previous_size = len(previous) + (1 if overlap else 0)
            if overlap_size + previous_size > overlap_chars:
                break
            overlap.append(previous)
            overlap_size += previous_size
        overlap.reverse()
        current = [*overlap, word]
        while overlap and not fits(current):
            overlap.pop(0)
            current = [*overlap, word]
        if not fits(current):
            raise ValueError("Un mot dépasse la limite de découpage configurée.")

    add_current()
    return chunks
