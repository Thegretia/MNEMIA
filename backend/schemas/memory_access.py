from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

from backend.domain.enums import AccessLevel, PublicationStatus
from backend.services.search.visibility import local_today


class AccessUpdate(BaseModel):
    access_level: AccessLevel
    embargo_until: date | None = None

    @model_validator(mode="after")
    def check_embargo_date(self) -> "AccessUpdate":
        if self.access_level == AccessLevel.EMBARGOED:
            if self.embargo_until is None:
                raise ValueError("Une date de fin d'embargo est requise.")
            if self.embargo_until <= local_today():
                raise ValueError("La date de fin d'embargo doit être dans le futur.")
        elif self.embargo_until is not None:
            raise ValueError("embargo_until n'est valable que pour un embargo.")
        return self


class MemoryAccessRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    theme: str | None
    publication_status: PublicationStatus
    access_level: AccessLevel
    embargo_until: date | None


class AccessCheck(BaseModel):
    allowed: bool
    reason: str
