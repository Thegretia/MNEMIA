"""Contrats JSON de la recherche. Noms de champs : contrat Import/Gestion (français)."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field

from backend.db.models.catalog import Memory, Program
from backend.domain.enums import ParticipantType
from backend.services.search.params import API_BY_ACCESS, API_BY_STATUS
from backend.services.search.service import References, SearchHit, SearchPage


class ProgramRead(BaseModel):
    code: str
    libelle: str
    affichage: str


class MemoryItem(BaseModel):
    id: UUID
    theme: str | None = Field(description="null si le thème reste à compléter (personnel seulement)")
    resume: str | None
    annee: int | None
    filiere: ProgramRead | None
    auteurs: list[str]
    encadrants: list[str]
    status: str = Field(description="a_verifier, publie, depublie ou archive")
    acces: str = Field(description="normal, confidentiel ou embargo")
    embargo_until: date | None
    created_at: datetime
    pdf_filename: str | None = Field(
        description="Nom du PDF original; null si aucun document privé n’est associé."
    )
    pdf_url: str | None = Field(
        description="Lien vers le PDF privé accessible; null si aucun PDF n'est stocké."
    )


class InterpretationRead(BaseModel):
    mots_cles: list[str]
    annees: list[int]
    filieres: list[str]
    auteurs: list[str]
    encadrants: list[str]


class CountsRead(BaseModel):
    a_verifier: int
    publie: int
    depublie: int
    archive: int
    total: int


class SearchResponse(BaseModel):
    items: list[MemoryItem]
    total: int
    page: int
    page_size: int
    interpretation: InterpretationRead
    counts: CountsRead | None = Field(
        default=None, description="Présent uniquement pour le personnel administratif."
    )


class ReferencesResponse(BaseModel):
    filieres: list[ProgramRead]
    annees: list[int]


def program_read(program: Program) -> ProgramRead:
    return ProgramRead(code=program.code, libelle=program.name, affichage=program.code)


def _names(memory: Memory, kind: ParticipantType) -> list[str]:
    selected = [p for p in memory.participants if p.participant_type == kind]
    return [p.person.full_name for p in sorted(selected, key=lambda p: p.position)]


def memory_item(hit: SearchHit) -> MemoryItem:
    memory = hit.memory
    return MemoryItem(
        id=memory.id,
        theme=memory.theme,
        resume=memory.abstract,
        annee=memory.year,
        filiere=program_read(memory.program) if memory.program else None,
        auteurs=_names(memory, ParticipantType.AUTHOR),
        encadrants=_names(memory, ParticipantType.SUPERVISOR),
        status=API_BY_STATUS[memory.publication_status],
        acces=API_BY_ACCESS[memory.access_level],
        embargo_until=memory.embargo_until,
        created_at=memory.created_at,
        pdf_filename=hit.pdf_filename,
        pdf_url=f"/api/v1/memoires/{memory.id}/pdf" if hit.has_pdf else None,
    )


def search_response(page: SearchPage) -> SearchResponse:
    """``counts`` is left unset for non-staff so the key is absent from the JSON."""
    fields = dict(
        items=[memory_item(hit) for hit in page.hits],
        total=page.total,
        page=page.page,
        page_size=page.page_size,
        interpretation=InterpretationRead(
            mots_cles=list(page.interpretation.keywords),
            annees=list(page.interpretation.years),
            filieres=list(page.interpretation.programs),
            auteurs=list(page.interpretation.authors),
            encadrants=list(page.interpretation.supervisors),
        ),
    )
    if page.counts is not None:
        fields["counts"] = CountsRead(**page.counts)
    return SearchResponse(**fields)


def references_response(references: References) -> ReferencesResponse:
    return ReferencesResponse(
        filieres=[program_read(program) for program in references.programs],
        annees=list(references.years),
    )
