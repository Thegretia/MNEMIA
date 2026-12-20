from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from backend.domain.enums import BatchStatus, JobStatus


class FileOutcome(StrEnum):
    """Résultat de la réception d'un fichier, avant tout traitement."""

    ACCEPTED = "accepted"    # nouveau fichier, traitement créé
    DUPLICATE = "duplicate"  # même empreinte SHA-256 : on réutilise l'existant (RG10)
    REJECTED = "rejected"    # format, taille ou lisibilité invalides


class ImportFileResult(BaseModel):
    """Une ligne par fichier envoyé : un fichier refusé n'arrête pas les autres (EX07)."""

    filename: str
    outcome: FileOutcome
    job_id: UUID | None = None
    reason: str | None = None


class ImportCreated(BaseModel):
    """Réponse de POST /imports."""

    batch_id: UUID
    total_files: int
    files: list[ImportFileResult]


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    status: JobStatus
    progress: int
    error_code: str | None
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None


class BatchRead(BaseModel):
    """État d'avancement d'un lot, avec le détail de chaque traitement."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: BatchStatus
    total_files: int
    processed_files: int
    succeeded_files: int
    failed_files: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    jobs: list[JobRead] = []


class RetryResult(BaseModel):
    """Réponse de la relance d'un traitement échoué."""

    job_id: UUID
    status: JobStatus