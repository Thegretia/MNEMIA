from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models.catalog import IndexedPassage, Memory
from backend.domain.enums import PublicationStatus, ReviewStatus

CHUNK_MAX_CHARS = 1000
CHUNK_OVERLAP_SENTENCES = 1
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")


class PassageNotAllowed(Exception):
    """Raised when a memory is not approved and published for indexing."""

    def __init__(self, message: str = "Seuls les mémoires approuvés et publiés peuvent être indexés.") -> None:
        super().__init__(message)


@dataclass(frozen=True)
class PassageDraft:
    page_number: int
    chunk_number: int
    content: str
    content_hash: str


def is_indexable(memory: Memory) -> bool:
    return (
        memory.publication_status == PublicationStatus.PUBLISHED
        and memory.review_status == ReviewStatus.APPROVED
    )


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").replace("\x00", "")
    text = re.sub(r"-\n(?=\w)", "", text)
    return re.sub(r"\s+", " ", text).strip()


def split_into_chunks(
    text: str, max_chars: int = CHUNK_MAX_CHARS,
    overlap_sentences: int = CHUNK_OVERLAP_SENTENCES,
) -> list[str]:
    if max_chars < 1 or overlap_sentences < 0:
        raise ValueError("Paramètres de découpage invalides.")
    text = normalize_text(text)
    if not text:
        return []
    sentences: list[str] = []
    for sentence in _SENTENCE_END.split(text):
        while len(sentence) > max_chars:
            sentences.append(sentence[:max_chars])
            sentence = sentence[max_chars:]
        if sentence:
            sentences.append(sentence)
    chunks: list[str] = []
    current: list[str] = []
    size = 0
    for sentence in sentences:
        if current and size + len(sentence) + 1 > max_chars:
            chunks.append(" ".join(current))
            current = current[-overlap_sentences:] if overlap_sentences else []
            size = sum(len(item) + 1 for item in current)
        current.append(sentence)
        size += len(sentence) + 1
    if current:
        chunks.append(" ".join(current))
    return chunks


def build_passages(pages: list[tuple[int, str]]) -> list[PassageDraft]:
    drafts: list[PassageDraft] = []
    for page_number, text in pages:
        if page_number < 1:
            raise ValueError("Le numéro de page doit commencer à 1.")
        for chunk_number, content in enumerate(split_into_chunks(text)):
            drafts.append(PassageDraft(
                page_number=page_number, chunk_number=chunk_number,
                content=content,
                content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(),
            ))
    return drafts


def replace_passages(
    session: Session, memory: Memory, pages: list[tuple[int, str]],
    document_id: UUID | None = None,
) -> int:
    if not is_indexable(memory):
        raise PassageNotAllowed()
    existing = session.scalars(select(IndexedPassage).where(
        IndexedPassage.memory_id == memory.id,
        IndexedPassage.document_id == document_id,
    )).all()
    for passage in existing:
        session.delete(passage)
    session.flush()
    drafts = build_passages(pages)
    session.add_all(IndexedPassage(
        memory_id=memory.id, document_id=document_id, page_number=d.page_number,
        chunk_number=d.chunk_number, content=d.content, content_hash=d.content_hash,
    ) for d in drafts)
    session.flush()
    return len(drafts)
