from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SemanticSearchRequest(BaseModel):
    q: str = Field(min_length=2, max_length=500, description="Question ou mots-clés")
    limit: int = Field(default=10, ge=1, le=50)
    year: int | None = Field(default=None, ge=1900, le=2100)
    program_id: UUID | None = None


class PassageHit(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    passage_id: UUID
    memory_id: UUID
    memory_theme: str
    page_number: int
    chunk_number: int
    content: str
    score: float = Field(description="Similarité cosinus, entre -1 et 1")


class SemanticSearchResponse(BaseModel):
    query: str
    model_name: str
    results: list[PassageHit]