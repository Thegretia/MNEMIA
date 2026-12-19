from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.core.config import Settings
from backend.db.models.catalog import IndexedPassage, Memory, PassageEmbedding
from backend.db.models.ingestion import DocumentSource
from backend.domain.enums import DocumentKind, DocumentStatus
from backend.services.embeddings import EMBED_BATCH_SIZE, EmbeddingError, EmbeddingProvider, check_vectors
from backend.services.passages import PassageNotAllowed, is_indexable, replace_passages


class SourceDocumentError(Exception):
    """Raised when the source PDF is absent, unsafe, unreadable, or empty."""

    def __init__(self, message: str = "Le PDF source est absent, illisible ou ne contient aucun texte exploitable.") -> None:
        super().__init__(message)


@dataclass(frozen=True)
class IndexingReport:
    passages: int
    embedded: int
    model_name: str


@dataclass(frozen=True)
class IndexStatus:
    memory_id: UUID
    indexable: bool
    passages: int
    embedded: int
    model_name: str


def extract_pdf_pages(path: Path) -> list[tuple[int, str]]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise SourceDocumentError("La dépendance pypdf n'est pas installée.") from exc
    try:
        reader = PdfReader(str(path), strict=False)
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:
                raise SourceDocumentError("Le PDF est chiffré et ne peut pas être lu.") from exc
        return [(number, page.extract_text() or "") for number, page in enumerate(reader.pages, 1)]
    except SourceDocumentError:
        raise
    except Exception as exc:
        raise SourceDocumentError("Impossible de lire le PDF source.") from exc


def resolve_storage_path(settings: Settings, storage_key: str) -> Path:
    root = Path(settings.storage_root).resolve()
    candidate = (root / storage_key).resolve()
    if candidate == root or root not in candidate.parents:
        raise SourceDocumentError("Référence de fichier invalide.")
    return candidate


def find_source_document(session: Session, memory: Memory) -> DocumentSource | None:
    return session.scalars(
        select(DocumentSource).where(
            DocumentSource.memory_id == memory.id,
            DocumentSource.kind == DocumentKind.MEMORY_PDF,
            DocumentSource.status == DocumentStatus.READY,
        ).order_by(DocumentSource.created_at.desc()).limit(1)
    ).first()


def embed_missing_passages(session: Session, memory: Memory, provider: EmbeddingProvider) -> int:
    if not is_indexable(memory):
        raise PassageNotAllowed()
    missing = session.scalars(
        select(IndexedPassage).where(
            IndexedPassage.memory_id == memory.id,
            ~IndexedPassage.embeddings.any(PassageEmbedding.model_name == provider.model_name),
        ).order_by(IndexedPassage.page_number, IndexedPassage.chunk_number)
    ).all()
    created = 0
    for start in range(0, len(missing), EMBED_BATCH_SIZE):
        batch = missing[start:start + EMBED_BATCH_SIZE]
        vectors = provider.embed_documents([passage.content for passage in batch])
        if len(vectors) != len(batch):
            raise EmbeddingError("Le fournisseur a renvoyé un nombre incorrect de vecteurs.")
        check_vectors(vectors, provider.dimensions)
        session.add_all(PassageEmbedding(
            passage_id=passage.id, model_name=provider.model_name,
            dimensions=provider.dimensions, vector=vector,
        ) for passage, vector in zip(batch, vectors))
        created += len(batch)
    session.flush()
    return created


def index_memory(
    session: Session, memory: Memory, pages: list[tuple[int, str]],
    provider: EmbeddingProvider, document_id: UUID | None = None,
) -> IndexingReport:
    count = replace_passages(session, memory, pages, document_id=document_id)
    embedded = embed_missing_passages(session, memory, provider)
    return IndexingReport(passages=count, embedded=embedded, model_name=provider.model_name)


def index_memory_from_pdf(
    session: Session, memory: Memory, provider: EmbeddingProvider, settings: Settings,
) -> IndexingReport:
    if not is_indexable(memory):
        raise PassageNotAllowed()
    document = find_source_document(session, memory)
    if document is None:
        raise SourceDocumentError("Aucun PDF prêt n'est associé à ce mémoire.")
    path = resolve_storage_path(settings, document.storage_key)
    if not path.is_file():
        raise SourceDocumentError("Le fichier PDF source est introuvable.")
    pages = extract_pdf_pages(path)
    if not any(text.strip() for _, text in pages):
        raise SourceDocumentError("Aucun texte extractible dans le PDF. Un OCR préalable est nécessaire.")
    # Replace only after successful extraction; transaction rollback protects against embedding errors.
    purge_passages(session, memory)
    return index_memory(session, memory, pages, provider, document_id=document.id)


def purge_passages(session: Session, memory: Memory) -> int:
    passage_ids = select(IndexedPassage.id).where(IndexedPassage.memory_id == memory.id)
    session.execute(delete(PassageEmbedding).where(PassageEmbedding.passage_id.in_(passage_ids)))
    result = session.execute(delete(IndexedPassage).where(IndexedPassage.memory_id == memory.id))
    session.flush()
    session.expire(memory, ["indexed_passages"])
    return int(result.rowcount or 0)


def get_index_status(session: Session, memory: Memory, provider: EmbeddingProvider) -> IndexStatus:
    passages = session.scalar(
        select(func.count()).select_from(IndexedPassage).where(IndexedPassage.memory_id == memory.id)
    )
    embedded = session.scalar(
        select(func.count(PassageEmbedding.id)).join(
            IndexedPassage, IndexedPassage.id == PassageEmbedding.passage_id
        ).where(
            IndexedPassage.memory_id == memory.id,
            PassageEmbedding.model_name == provider.model_name,
            PassageEmbedding.dimensions == provider.dimensions,
        )
    )
    return IndexStatus(
        memory_id=memory.id, indexable=is_indexable(memory),
        passages=int(passages or 0), embedded=int(embedded or 0),
        model_name=provider.model_name,
    )
