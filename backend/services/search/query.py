"""Construction du SELECT : filtres, droits, score lexical, pagination.

Tout passe par SQLAlchemy avec paramètres liés. Un seul calcul lexical par champ
(``ts_rank_cd`` sur ``search_vector``) ; le terme « nom de participant » est une règle
métier, pas un second score lexical.
"""

from __future__ import annotations

import operator
from dataclasses import dataclass
from functools import reduce

from sqlalchemy import (
    ColumnElement,
    Float,
    Select,
    and_,
    case,
    cast,
    exists,
    func,
    literal,
    literal_column,
    or_,
    select,
)
from sqlalchemy.dialects.postgresql import REGCONFIG, TSVECTOR

from backend.db.models.catalog import Memory, MemoryParticipant, Person, Program
from backend.db.models.ingestion import DocumentSource
from backend.domain.enums import (
    AccessLevel,
    DocumentKind,
    DocumentStatus,
    ParticipantType,
    PublicationStatus,
)
from backend.services.search.preprocess import Keyword

TS_CONFIG = "mnemia_fr"
NAME_MATCH_WEIGHT = 0.5
MIN_NAME_TERM_CHARS = 3

# Colonne générée créée par la migration 0002, volontairement absente de l'ORM.
SEARCH_VECTOR = literal_column("memories.search_vector", TSVECTOR)


@dataclass(frozen=True)
class SearchCriteria:
    keywords: tuple[Keyword, ...] = ()
    years: tuple[int, ...] = ()
    program_codes: tuple[str, ...] = ()
    authors: tuple[str, ...] = ()
    supervisors: tuple[str, ...] = ()
    theme: str | None = None
    status: PublicationStatus | None = None
    access: AccessLevel | None = None


def escape_like(value: str) -> str:
    """Escape ``\\``, ``%`` and ``_`` so user text is matched literally by LIKE."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _tsquery(text: str) -> ColumnElement:
    return func.plainto_tsquery(cast(literal(TS_CONFIG), REGCONFIG), text)


def _matches(vector: ColumnElement, text: str) -> ColumnElement[bool]:
    return vector.bool_op("@@")(_tsquery(text))


def _participant_exists(*person_conditions: ColumnElement[bool], kind: ParticipantType | None = None):
    conditions = [MemoryParticipant.memory_id == Memory.id, *person_conditions]
    if kind is not None:
        conditions.append(MemoryParticipant.participant_type == kind)
    return (
        select(literal(1))
        .select_from(MemoryParticipant)
        .join(Person, Person.id == MemoryParticipant.person_id)
        .where(*conditions)
        .correlate(Memory)
        .exists()
    )


def _name_contains(word: str) -> ColumnElement[bool]:
    return Person.normalized_name.like(f"%{escape_like(word)}%", escape="\\")


def _person_filter(kind: ParticipantType, name: str) -> ColumnElement[bool]:
    """Participation of ``kind`` whose normalized name contains every word of ``name``."""
    words = name.split()
    return _participant_exists(*(_name_contains(word) for word in words), kind=kind)


def _name_match(term: str) -> ColumnElement[bool]:
    return _participant_exists(_name_contains(term))


def text_condition(keywords: tuple[Keyword, ...]) -> ColumnElement[bool] | None:
    """At least one strong keyword matches (weak ones only if there is no strong one)."""
    if not keywords:
        return None
    strong = [keyword for keyword in keywords if keyword.weight >= 1.0]
    terms = strong or list(keywords)
    clauses: list[ColumnElement[bool]] = []
    for keyword in terms:
        clauses.append(_matches(SEARCH_VECTOR, keyword.text))
        if len(keyword.text) >= MIN_NAME_TERM_CHARS:
            clauses.append(_name_match(keyword.text))
    return or_(*clauses)


def filter_conditions(criteria: SearchCriteria) -> list[ColumnElement[bool]]:
    """Hard filters: families combine with AND, values of one family with OR."""
    conditions: list[ColumnElement[bool]] = []
    if criteria.years:
        conditions.append(Memory.year.in_(criteria.years))
    if criteria.program_codes:
        codes = [code.casefold() for code in criteria.program_codes]
        conditions.append(
            Memory.program_id.in_(select(Program.id).where(func.lower(Program.code).in_(codes)))
        )
    if criteria.authors:
        conditions.append(or_(*(_person_filter(ParticipantType.AUTHOR, n) for n in criteria.authors)))
    if criteria.supervisors:
        conditions.append(
            or_(*(_person_filter(ParticipantType.SUPERVISOR, n) for n in criteria.supervisors))
        )
    if criteria.theme:
        # `search_vector @@` est impliqué par la condition sur le thème seul : il laisse
        # l'index GIN écarter les fiches, la condition sur le thème précise ensuite.
        conditions.append(_matches(SEARCH_VECTOR, criteria.theme))
        conditions.append(
            _matches(func.to_tsvector(cast(literal(TS_CONFIG), REGCONFIG), Memory.theme), criteria.theme)
        )
    if criteria.status is not None:
        conditions.append(Memory.publication_status == criteria.status)
    if criteria.access is not None:
        conditions.append(Memory.access_level == criteria.access)
    return conditions


def score_expression(keywords: tuple[Keyword, ...]) -> ColumnElement[float]:
    """Σ poids × ts_rank_cd(search_vector, terme) + Σ 0,5 × poids × [nom correspondant]."""
    if not keywords:
        return literal(0.0, type_=Float)
    parts: list[ColumnElement] = []
    for keyword in keywords:
        part: ColumnElement = keyword.weight * func.ts_rank_cd(
            SEARCH_VECTOR, _tsquery(keyword.text), type_=Float
        )
        if len(keyword.text) >= MIN_NAME_TERM_CHARS:
            part = part + case(
                (_name_match(keyword.text), NAME_MATCH_WEIGHT * keyword.weight), else_=0.0
            )
        parts.append(part)
    return reduce(operator.add, parts)


def has_pdf_expression() -> ColumnElement[bool]:
    return (
        select(literal(1))
        .select_from(DocumentSource)
        .where(
            DocumentSource.memory_id == Memory.id,
            DocumentSource.kind == DocumentKind.MEMORY_PDF,
            DocumentSource.status.in_([DocumentStatus.RECEIVED, DocumentStatus.READY]),
        )
        .correlate(Memory)
        .exists()
    )


def pdf_filename_expression() -> ColumnElement[str | None]:
    return (
        select(DocumentSource.original_filename)
        .where(
            DocumentSource.memory_id == Memory.id,
            DocumentSource.kind == DocumentKind.MEMORY_PDF,
            DocumentSource.status.in_([DocumentStatus.RECEIVED, DocumentStatus.READY]),
        )
        .order_by(DocumentSource.created_at.desc(), DocumentSource.id.desc())
        .limit(1)
        .correlate(Memory)
        .scalar_subquery()
    )


def build_conditions(
    criteria: SearchCriteria, visibility: ColumnElement[bool]
) -> list[ColumnElement[bool]]:
    """Visibility first: rights live in the WHERE, never applied after pagination."""
    conditions = [visibility, *filter_conditions(criteria)]
    text = text_condition(criteria.keywords)
    if text is not None:
        conditions.append(text)
    return conditions


def count_statement(conditions: list[ColumnElement[bool]]) -> Select:
    return select(func.count()).select_from(Memory).where(and_(*conditions))


def page_statement(
    criteria: SearchCriteria,
    conditions: list[ColumnElement[bool]],
    *,
    page: int,
    page_size: int,
) -> Select:
    return (
        search_statement(criteria, conditions)
        .limit(page_size)
        .offset((page - 1) * page_size)
    )


def search_statement(
    criteria: SearchCriteria, conditions: list[ColumnElement[bool]]
) -> Select:
    """Complete ordered result set, shared by detail/list/export use cases."""
    score = score_expression(criteria.keywords).label("score")
    return (
        select(
            Memory,
            score,
            has_pdf_expression().label("has_pdf"),
            pdf_filename_expression().label("pdf_filename"),
        )
        .where(and_(*conditions))
        .order_by(score.desc(), Memory.year.desc().nulls_last(), Memory.id)
    )
