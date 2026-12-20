"""HTTP contracts for memory chat and page-text indexing."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PageText(BaseModel):
    page_number: int = Field(ge=1)
    text: str = Field(max_length=500_000)


class IndexPagesRequest(BaseModel):
    """Common format for temporary PDF extraction and future Axis 1 OCR output."""

    document_id: UUID
    pages: list[PageText] = Field(min_length=1, max_length=2000)
    model_versions: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def pages_must_be_unique(self) -> "IndexPagesRequest":
        numbers = [page.page_number for page in self.pages]
        if len(numbers) != len(set(numbers)):
            raise ValueError("Chaque numéro de page ne peut apparaître qu’une fois.")
        if sum(len(page.text.encode("utf-8")) for page in self.pages) > 50 * 1024 * 1024:
            raise ValueError("Le texte cumulé dépasse la limite de 50 Mio.")
        if len(self.model_versions) > 20 or any(
            not key.strip() or len(key) > 80 or len(value) > 160
            for key, value in self.model_versions.items()
        ):
            raise ValueError("Les informations de version des modèles sont invalides.")
        return self


class IndexResult(BaseModel):
    memory_id: UUID
    document_id: UUID
    job_id: UUID | None = None
    status: str
    pages_received: int
    pages_indexed: int
    chunks_indexed: int
    embedding_model: str
    warnings: list[str] = Field(default_factory=list)


class ChatAsk(BaseModel):
    session_id: UUID | None = Field(
        default=None,
        description=(
            "Laisser absent/null pour démarrer une conversation. Pour continuer, recopier ici le `session_id` "
            "renvoyé par la réponse précédente de cette même conversation."
        ),
    )
    question: str = Field(
        min_length=1,
        max_length=2000,
        description="Question sur le mémoire ouvert; une relance courte réutilise le contexte précédent si le session_id est fourni.",
    )

    @model_validator(mode="after")
    def question_is_not_blank(self) -> "ChatAsk":
        if not self.question.strip():
            raise ValueError("La question ne peut pas être vide.")
        self.question = self.question.strip()
        return self


class ChatSource(BaseModel):
    passage_id: UUID
    page_number: int
    excerpt: str
    similarity: float


class ChatAnswer(BaseModel):
    session_id: UUID
    message_id: UUID
    answer: str
    sources: list[ChatSource]
    model: str
    created_at: datetime


class ChatMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: str
    content: str
    source_pages: list[int]
    rating: int | None
    created_at: datetime


class ChatSessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    memory_id: UUID
    title: str | None
    created_at: datetime
    updated_at: datetime


class ChatHistory(BaseModel):
    session_id: UUID
    memory_id: UUID
    title: str | None
    messages: list[ChatMessageRead]


class RatingUpdate(BaseModel):
    rating: int = Field(ge=1, le=5)


class RatingRead(BaseModel):
    message_id: UUID
    rating: int


