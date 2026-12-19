from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.orm import Session

from backend.db.models.catalog import IndexedPassage, Memory, PassageEmbedding
from backend.db.models.identity import User
from backend.domain.enums import AccessLevel, PublicationStatus, ReviewStatus
from backend.schemas.semantic_search import PassageHit, SemanticSearchRequest, SemanticSearchResponse
from backend.services.embeddings import EmbeddingProvider, check_vectors, cosine_similarity
from backend.services.roles import effective_role_codes

STAFF_ROLE = "admin_staff"
LOCAL_TIMEZONE = "Africa/Douala"
CANDIDATE_FACTOR = 5          # candidats lus par résultat voulu, avant limite par mémoire
CANDIDATE_CAP = 250


def local_today(now: datetime | None = None) -> date:
    
    try:
        zone: timezone | ZoneInfo = ZoneInfo(LOCAL_TIMEZONE)
    except ZoneInfoNotFoundError:
        zone = timezone(timedelta(hours=1))
    return (now or datetime.now(UTC)).astimezone(zone).date()


def is_staff(user: User) -> bool:
    return STAFF_ROLE in effective_role_codes(user)


def searchable_condition(user: User, today: date) -> ColumnElement[bool]:
    
    approved_and_published = and_(
        Memory.publication_status == PublicationStatus.PUBLISHED,
        Memory.review_status == ReviewStatus.APPROVED,
    )
    if is_staff(user):
        return approved_and_published
    return and_(
        approved_and_published,
        or_(
            Memory.access_level == AccessLevel.NORMAL,
            and_(
                Memory.access_level == AccessLevel.EMBARGOED,
                Memory.embargo_until.is_not(None),
                Memory.embargo_until < today,
            ),
        ),
    )


def _candidate_limit(request: SemanticSearchRequest) -> int:
    return min(request.limit * CANDIDATE_FACTOR, CANDIDATE_CAP)


def _base_query(request: SemanticSearchRequest, user: User, provider: EmbeddingProvider, today: date):
    query = (
        select(IndexedPassage, Memory, PassageEmbedding)
        .join(PassageEmbedding, PassageEmbedding.passage_id == IndexedPassage.id)
        .join(Memory, Memory.id == IndexedPassage.memory_id)
        .where(
            PassageEmbedding.model_name == provider.model_name,
            PassageEmbedding.dimensions == provider.dimensions,
            PassageEmbedding.vector.is_not(None),
            searchable_condition(user, today),
        )
    )
    if request.year is not None:
        query = query.where(Memory.year == request.year)
    if request.program_id is not None:
        query = query.where(Memory.program_id == request.program_id)
    return query


def _ranked_postgres(session: Session, query, query_vector: list[float], limit: int):
    distance = PassageEmbedding.vector.cosine_distance(query_vector)
    rows = session.execute(
        query.add_columns(distance.label("distance")).order_by(distance).limit(limit)
    ).all()
    return [(passage, memory, 1.0 - float(dist)) for passage, memory, _, dist in rows]


def _ranked_python(session: Session, query, query_vector: list[float], limit: int):
    scored = [
        (passage, memory, cosine_similarity(query_vector, embedding.vector or []))
        for passage, memory, embedding in session.execute(query).all()
    ]
    scored.sort(key=lambda item: item[2], reverse=True)
    return scored[:limit]


def search_passages(
    session: Session,
    user: User,
    request: SemanticSearchRequest,
    provider: EmbeddingProvider,
    today: date | None = None,
) -> SemanticSearchResponse:
    query_vector = provider.embed_query(request.q)
    check_vectors([query_vector], provider.dimensions)
    if not any(query_vector):
        return SemanticSearchResponse(query=request.q, model_name=provider.model_name, results=[])

    query = _base_query(request, user, provider, today or local_today())
    limit = _candidate_limit(request)
    if session.get_bind().dialect.name == "postgresql":
        ranked = _ranked_postgres(session, query, query_vector, limit)
    else:
        ranked = _ranked_python(session, query, query_vector, limit)

    hits: list[PassageHit] = []
    per_memory: dict = {}
    for passage, memory, score in ranked:
        if request.min_score is not None and score < request.min_score:
            continue
        if per_memory.get(memory.id, 0) >= request.max_per_memory:
            continue
        per_memory[memory.id] = per_memory.get(memory.id, 0) + 1
        hits.append(
            PassageHit(
                passage_id=passage.id,
                memory_id=memory.id,
                document_id=passage.document_id,
                memory_theme=memory.theme,
                year=memory.year,
                page_number=passage.page_number,
                chunk_number=passage.chunk_number,
                content=passage.content,
                score=round(score, 6),
            )
        )
        if len(hits) >= request.limit:
            break
    return SemanticSearchResponse(query=request.q, model_name=provider.model_name, results=hits)
