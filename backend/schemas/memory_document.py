from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from backend.domain.enums import DocumentStatus


class MemoryPdfRead(BaseModel):
    id: UUID
    memory_id: UUID
    filename: str
    media_type: str
    size_bytes: int
    status: DocumentStatus
    created_at: datetime

