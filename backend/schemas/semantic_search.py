from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SemanticSearchRequest(BaseModel):
    q: str = Field(min_length=2, max_length=500, description="Question ou mots-clés")
    limit: int = Field(default=10, ge=1, le=50, description="Nombre maximal de passages renvoyés")
    year: int | None = Field(default=None, ge=1900, le=2100, description="Filtrer par année")
    program_id: UUID | None = Field(default=None, description="Filtrer par filière")
    max_per_memory: int = Field(
        default=3, ge=1, le=10, description="Passages maximum renvoyés pour un même mémoire"
    )
    min_score: float | None = Field(
        default=None, ge=-1, le=1, description="Score minimal de similarité (optionnel)"
    )


class PassageHit(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    passage_id: UUID
    memory_id: UUID
    document_id: UUID | None = Field(
        default=None, description="PDF source, pour ouvrir le lecteur à la bonne page"
    )
    memory_theme: str
    year: int | None = None
    page_number: int = Field(description="Numéro de page (à partir de 1) dans le PDF")
    chunk_number: int
    content: str
    score: float = Field(description="Similarité cosinus, entre -1 et 1")


class SemanticSearchResponse(BaseModel):
    query: str
    model_name: str
    results: list[PassageHit]


class IndexStatusRead(BaseModel):
    memory_id: UUID
    indexable: bool = Field(description="Vrai si le mémoire est approuvé et publié")
    passages: int
    embedded: int = Field(description="Passages dotés d'un embedding pour le modèle courant")
    model_name: str


class IndexingReportRead(BaseModel):
    memory_id: UUID
    passages: int
    embedded: int
    model_name: str
