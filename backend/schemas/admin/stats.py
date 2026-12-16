"""Contrats JSON des statistiques administratives (BF24)."""

from uuid import UUID

from pydantic import BaseModel, Field


class CountByKey(BaseModel):
    key: str
    count: int


class YearStat(BaseModel):
    year: int | None = Field(description="`null` : année non renseignée sur la fiche.")
    total: int
    published: int


class ProgramStat(BaseModel):
    program_id: UUID | None = Field(description="`null` : filière non renseignée.")
    code: str | None
    name: str
    total: int
    published: int


class SupervisorStat(BaseModel):
    person_id: UUID
    full_name: str
    total: int
    published: int


class MemoryStats(BaseModel):
    total: int
    by_publication_status: list[CountByKey]
    by_access_level: list[CountByKey]
    by_review_status: list[CountByKey]
    by_year: list[YearStat]
    by_program: list[ProgramStat]
    by_supervisor: list[SupervisorStat]


class AccountStats(BaseModel):
    total: int
    by_status: list[CountByKey]
    by_role: list[CountByKey] = Field(description="Rôles attribués et actifs, sans héritage.")


class ProcessingStats(BaseModel):
    import_batches_by_status: list[CountByKey]
    jobs_by_status: list[CountByKey]


class StatsFilters(BaseModel):
    year_from: int | None
    year_to: int | None
    program_id: UUID | None


class AdminStatsOverview(BaseModel):
    filters: StatsFilters
    memories: MemoryStats
    accounts: AccountStats
    processing: ProcessingStats
