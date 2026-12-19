from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DocumentRead(BaseModel):
    """Métadonnées d'un document. La clé et le chemin de stockage ne sont jamais exposés."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    memory_id: UUID | None
    original_filename: str
    media_type: str
    kind: str
    status: str
    size_bytes: int
    sha256: str
    version: int
    replaces_id: UUID | None
    is_temporary: bool
    uploaded_by_id: UUID
    created_at: datetime
    is_current: bool = Field(
        default=False, description="Vrai si c'est le PDF actuellement servi pour le mémoire."
    )


class DocumentUploadResult(BaseModel):
    document: DocumentRead
    probable_duplicates: list[UUID] = Field(
        default_factory=list,
        description="Documents déjà stockés avec la même empreinte SHA-256 (avertissement, non bloquant).",
    )


class LinkDocumentRequest(BaseModel):
    memory_id: UUID


class StorageCheckReport(BaseModel):
    healthy: bool = Field(
        description=(
            "Vrai si chaque référence en base pointe vers un fichier présent et intact "
            "ET si aucun fichier privé n'est orphelin (sans référence en base). "
            "Sans verify_hashes, l'intégrité n'est contrôlée que par la taille."
        )
    )
    checked_documents: int
    verified_hashes: bool
    missing_files: list[UUID]
    size_mismatches: list[UUID]
    hash_mismatches: list[UUID]
    orphan_files: int = Field(description="Fichiers présents sur disque sans référence en base.")
