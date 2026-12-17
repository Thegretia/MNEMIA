"""Statistiques administratives (BF24) : agrégats calculés par la base, sans charger les fiches.

Les filtres (années, filière) portent sur les mémoires ; les comptes et les traitements sont
toujours comptés globalement.
"""

from __future__ import annotations

from enum import Enum
from uuid import UUID

from sqlalchemy import Select, case, func, select
from sqlalchemy.orm import Session

from backend.db.models.catalog import Memory, MemoryParticipant, Person, Program
from backend.db.models.identity import Role, User, UserRole
from backend.db.models.ingestion import ImportBatch, ProcessingJob
from backend.domain.enums import ParticipantType, PublicationStatus
from backend.schemas.admin.stats import (
    AccountStats,
    AdminStatsOverview,
    CountByKey,
    MemoryStats,
    ProcessingStats,
    ProgramStat,
    StatsFilters,
    SupervisorStat,
    YearStat,
)


def _published_count():
    return func.coalesce(
        func.sum(case((Memory.publication_status == PublicationStatus.PUBLISHED, 1), else_=0)), 0
    )


def _filtered_memory_ids(
    year_from: int | None, year_to: int | None, program_id: UUID | None
) -> Select:
    statement = select(Memory.id)
    if year_from is not None:
        statement = statement.where(Memory.year >= year_from)
    if year_to is not None:
        statement = statement.where(Memory.year <= year_to)
    if program_id is not None:
        statement = statement.where(Memory.program_id == program_id)
    return statement


def _count_by(session: Session, column, *, where=None) -> list[CountByKey]:
    statement = select(column, func.count()).group_by(column).order_by(column)
    if where is not None:
        statement = statement.where(where)
    return [
        CountByKey(key=key.value if isinstance(key, Enum) else str(key), count=count)
        for key, count in session.execute(statement).all()
    ]


def compute_overview(
    session: Session,
    *,
    year_from: int | None = None,
    year_to: int | None = None,
    program_id: UUID | None = None,
    supervisor_limit: int = 20,
) -> AdminStatsOverview:
    memory_ids = _filtered_memory_ids(year_from, year_to, program_id)
    in_scope = Memory.id.in_(memory_ids)

    by_year = [
        YearStat(year=year, total=total, published=published)
        for year, total, published in session.execute(
            select(Memory.year, func.count(), _published_count())
            .where(in_scope)
            .group_by(Memory.year)
            .order_by(Memory.year.desc().nulls_last())
        ).all()
    ]

    by_program = [
        ProgramStat(
            program_id=program_identifier,
            code=code,
            name=name or "Filière non renseignée",
            total=total,
            published=published,
        )
        for program_identifier, code, name, total, published in session.execute(
            select(Memory.program_id, Program.code, Program.name, func.count(), _published_count())
            .select_from(Memory)
            .outerjoin(Program, Program.id == Memory.program_id)
            .where(in_scope)
            .group_by(Memory.program_id, Program.code, Program.name)
            .order_by(func.count().desc(), Program.name)
        ).all()
    ]

    by_supervisor = [
        SupervisorStat(person_id=person_id, full_name=full_name, total=total, published=published)
        for person_id, full_name, total, published in session.execute(
            select(
                Person.id,
                Person.full_name,
                func.count(func.distinct(Memory.id)),
                _published_count(),
            )
            .select_from(MemoryParticipant)
            .join(Person, Person.id == MemoryParticipant.person_id)
            .join(Memory, Memory.id == MemoryParticipant.memory_id)
            .where(
                MemoryParticipant.participant_type == ParticipantType.SUPERVISOR,
                in_scope,
            )
            .group_by(Person.id, Person.full_name)
            .order_by(func.count(func.distinct(Memory.id)).desc(), Person.full_name)
            .limit(supervisor_limit)
        ).all()
    ]

    memories = MemoryStats(
        total=session.scalar(select(func.count()).select_from(Memory).where(in_scope)) or 0,
        by_publication_status=_count_by(session, Memory.publication_status, where=in_scope),
        by_access_level=_count_by(session, Memory.access_level, where=in_scope),
        by_review_status=_count_by(session, Memory.review_status, where=in_scope),
        by_year=by_year,
        by_program=by_program,
        by_supervisor=by_supervisor,
    )

    accounts = AccountStats(
        total=session.scalar(select(func.count()).select_from(User)) or 0,
        by_status=_count_by(session, User.account_status),
        by_role=[
            CountByKey(key=code, count=count)
            for code, count in session.execute(
                select(Role.code, func.count(func.distinct(UserRole.user_id)))
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.is_active.is_(True))
                .group_by(Role.code)
                .order_by(Role.code)
            ).all()
        ],
    )

    processing = ProcessingStats(
        import_batches_by_status=_count_by(session, ImportBatch.status),
        jobs_by_status=_count_by(session, ProcessingJob.status),
    )

    return AdminStatsOverview(
        filters=StatsFilters(year_from=year_from, year_to=year_to, program_id=program_id),
        memories=memories,
        accounts=accounts,
        processing=processing,
    )
