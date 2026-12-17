"""Orchestration de la recherche : droits, prétraitement, requête, chargement des relations.

Flux : refus des filtres réservés → validation → prétraitement → fusion des critères
→ droits **dans** le SQL → comptage → page notée → chargement groupé → ``SearchPage``.
Le nombre de requêtes SQL ne dépend pas du nombre de résultats.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from backend.db.models.catalog import Memory, MemoryParticipant, Program
from backend.db.models.identity import User
from backend.domain.enums import PublicationStatus
from backend.services.search.errors import ForbiddenFilter
from backend.services.search.params import (
    API_BY_STATUS,
    SearchFilters,
    SearchRequest,
    parse_request,
    present,
)
from backend.services.search.preprocess import PreparedQuery, ProgramRef, prepare_query
from backend.services.search.query import (
    SearchCriteria,
    build_conditions,
    count_statement,
    page_statement,
)
from backend.services.search.visibility import is_staff, visible_memory_condition

RESERVED_FILTERS = (("statut", "statut"), ("acces", "acces"))


@dataclass(frozen=True)
class SearchHit:
    memory: Memory
    score: float
    has_pdf: bool


@dataclass(frozen=True)
class Interpretation:
    keywords: tuple[str, ...]
    years: tuple[int, ...]
    programs: tuple[str, ...]
    authors: tuple[str, ...]
    supervisors: tuple[str, ...]


@dataclass(frozen=True)
class SearchPage:
    hits: tuple[SearchHit, ...]
    total: int
    page: int
    page_size: int
    interpretation: Interpretation
    counts: dict[str, int] | None


@dataclass(frozen=True)
class References:
    programs: tuple[Program, ...]
    years: tuple[int, ...]


def _forbid_reserved_filters(request: SearchRequest, user: User) -> None:
    if is_staff(user):
        return
    used = tuple(name for name, attr in RESERVED_FILTERS if present(getattr(request, attr)))
    if used:
        raise ForbiddenFilter(
            "Ces filtres sont réservés au personnel administratif.", filters=used
        )


def _merge(prepared: PreparedQuery, filters: SearchFilters) -> SearchCriteria:
    """An explicit parameter replaces the criterion of the same family found in ``q``."""
    return SearchCriteria(
        keywords=prepared.keywords,
        years=(filters.year,) if filters.year is not None else prepared.years,
        program_codes=(
            (filters.program_code,) if filters.program_code is not None else prepared.program_codes
        ),
        authors=(filters.author,) if filters.author else prepared.authors,
        supervisors=(filters.supervisor,) if filters.supervisor else prepared.supervisors,
        theme=filters.theme,
        status=filters.status,
        access=filters.access,
    )


def _interpretation(criteria: SearchCriteria) -> Interpretation:
    return Interpretation(
        keywords=tuple(keyword.text for keyword in criteria.keywords),
        years=criteria.years,
        programs=criteria.program_codes,
        authors=criteria.authors,
        supervisors=criteria.supervisors,
    )


def catalogue_counts(session: Session) -> dict[str, int]:
    """Counts over the whole catalogue, by publication status (staff only)."""
    rows = session.execute(
        select(Memory.publication_status, func.count()).group_by(Memory.publication_status)
    ).all()
    by_status = {status: count for status, count in rows}
    counts = {API_BY_STATUS[status]: by_status.get(status, 0) for status in PublicationStatus}
    counts["total"] = sum(by_status.values())
    return counts


def search_memories(
    session: Session, user: User, request: SearchRequest, today: date
) -> SearchPage:
    _forbid_reserved_filters(request, user)

    programs = session.scalars(select(Program).order_by(Program.code)).all()
    filters = parse_request(request, {p.code.casefold(): p.code for p in programs}, today)
    prepared = prepare_query(
        filters.q,
        [ProgramRef(p.code, p.name) for p in programs if p.is_active],
        today,
    )
    criteria = _merge(prepared, filters)

    conditions = build_conditions(criteria, visible_memory_condition(user, today))
    total = session.scalar(count_statement(conditions)) or 0
    rows = session.execute(
        page_statement(criteria, conditions, page=filters.page, page_size=filters.page_size)
        .options(
            joinedload(Memory.program),
            selectinload(Memory.participants).joinedload(MemoryParticipant.person),
        )
    ).all()
    hits = tuple(
        SearchHit(memory=memory, score=float(score or 0.0), has_pdf=bool(has_pdf))
        for memory, score, has_pdf in rows
    )
    return SearchPage(
        hits=hits,
        total=total,
        page=filters.page,
        page_size=filters.page_size,
        interpretation=_interpretation(criteria),
        counts=catalogue_counts(session) if is_staff(user) else None,
    )


def get_references(session: Session, user: User, today: date) -> References:
    """Active programs, and the years of the memories this user may see (newest first)."""
    programs = session.scalars(
        select(Program).where(Program.is_active.is_(True)).order_by(Program.code)
    ).all()
    years = session.scalars(
        select(Memory.year)
        .where(visible_memory_condition(user, today), Memory.year.is_not(None))
        .distinct()
        .order_by(Memory.year.desc())
    ).all()
    return References(programs=tuple(programs), years=tuple(int(year) for year in years))
