from uuid import UUID

from pydantic import BaseModel, ConfigDict

from backend.domain.enums import AccessLevel, PublicationStatus, ReviewStatus


class PublishRequest(BaseModel):
    confirm_duplicate: bool = False


class DuplicateCandidate(BaseModel):
    id: UUID
    theme: str | None
    year: int | None
    publication_status: PublicationStatus
    reason: str


class MemoryStatusRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    theme: str | None
    publication_status: PublicationStatus
    review_status: ReviewStatus
    access_level: AccessLevel
