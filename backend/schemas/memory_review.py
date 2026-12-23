from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.domain.enums import AccessLevel, PublicationStatus, ReviewStatus

PersonName = Annotated[str, Field(min_length=1, max_length=180)]
# Plafonds de saisie : un thème tient sur une ligne, un résumé sur quelques pages, une fiche a peu d'auteurs.
Theme = Annotated[str, Field(min_length=1, max_length=500)]
Abstract = Annotated[str, Field(max_length=10_000)]
PersonList = Annotated[list[PersonName], Field(max_length=20)]


class MemoryCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    theme: Theme
    abstract: Abstract | None = None
    year: int | None = Field(default=None, ge=1900, le=2100)
    program_code: str | None = Field(default=None, max_length=40)
    authors: PersonList = Field(default_factory=list)
    supervisors: PersonList = Field(default_factory=list)


class MemoryUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    theme: Theme | None = None
    abstract: Abstract | None = None
    year: int | None = Field(default=None, ge=1900, le=2100)
    program_code: str | None = Field(default=None, max_length=40)
    authors: PersonList | None = None
    supervisors: PersonList | None = None


class ReviewDecision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    status: ReviewStatus
    comment: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def status_must_be_a_decision(self) -> "ReviewDecision":
        if self.status == ReviewStatus.NOT_REVIEWED:
            raise ValueError("Choisir approved, needs_correction ou rejected.")
        return self


class MemoryReviewRead(BaseModel):
    id: UUID
    theme: str | None
    abstract: str | None
    year: int | None
    program_code: str | None
    authors: list[str]
    supervisors: list[str]
    publication_status: PublicationStatus
    review_status: ReviewStatus
    access_level: AccessLevel
    embargo_until: date | None
    reviewed_by_id: UUID | None
    missing_fields: list[str] = Field(description="Champs restés vides, à compléter.")
