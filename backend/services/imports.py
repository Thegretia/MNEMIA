"""Import des documents : réception, idempotence et suivi des lots.

Ce module ne fait jamais de commit : c'est la route qui valide la transaction.
"""
import hashlib
import unicodedata                                   
from collections.abc import Callable                 
from dataclasses import dataclass, field             
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any                               
from uuid import UUID                                

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.core.config import Settings
from backend.db.models.catalog import Memory, MemoryParticipant, Person   # nouveau
from backend.db.models.identity import User
from backend.db.models.ingestion import (
    DocumentSource,
    ExtractionResult,                                
    ImportBatch,
    ProcessingJob,
)
from backend.domain.enums import (
    BatchStatus,
    DocumentKind,
    DocumentStatus,
    JobStatus,
    JobType,
    ParticipantType,                                 
    PublicationStatus,                               
    ReviewStatus,                                   
)
from backend.schemas.imports import FileOutcome, ImportFileResult

# Signatures des premiers octets (le format se lit dans le contenu, pas dans l'extension).
SIGNATURES: dict[bytes, tuple[str, str, DocumentKind]] = {
    b"%PDF": ("application/pdf", ".pdf", DocumentKind.MEMORY_PDF),
    b"\xff\xd8\xff": ("image/jpeg", ".jpg", DocumentKind.COVER_IMAGE),
    b"\x89PNG": ("image/png", ".png", DocumentKind.COVER_IMAGE),
}

FINISHED_STATUSES = {
    JobStatus.SUCCEEDED,
    JobStatus.NOT_RECOGNIZED,
    JobStatus.FAILED,
    JobStatus.CANCELLED,
}


class FileRejected(Exception):
    """Fichier refusé : le message est affiché tel quel à l'utilisateur."""


def inspect_file(data: bytes, max_bytes: int) -> tuple[str, str, DocumentKind]:
    """Contrôle minimal (taille, format). Le contrôle de lisibilité reste à 2.3 / Marlone."""
    if not data:
        raise FileRejected("Le fichier est vide.")
    if len(data) > max_bytes:
        raise FileRejected(f"Le fichier dépasse {max_bytes // (1024 * 1024)} Mo.")
    for signature, info in SIGNATURES.items():
        if data.startswith(signature):
            return info
    raise FileRejected("Format non accepté : seuls PDF, JPG et PNG sont autorisés.")


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def job_idempotency_key(sha256: str) -> str:
    """RG10 : l'identifiant du traitement dérive de l'empreinte du fichier."""
    return f"memory_import:{sha256}"


def _store_file(settings: Settings, sha256: str, extension: str, data: bytes) -> str:
    """Stockage provisoire sur disque, à remplacer par celui de 2.2 (Nga) quand il existera."""
    storage_key = f"{sha256[:2]}/{sha256}{extension}"
    path: Path = settings.storage_root / storage_key
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return storage_key


def _find_job(session: Session, sha256: str) -> ProcessingJob | None:
    return session.scalar(
        select(ProcessingJob).where(ProcessingJob.idempotency_key == job_idempotency_key(sha256))
    )


def refresh_batch(session: Session, batch: ImportBatch) -> ImportBatch:
    """Recalcule les compteurs et le statut du lot à partir de ses traitements."""
    session.flush()
    jobs = list(session.scalars(select(ProcessingJob).where(ProcessingJob.batch_id == batch.id)))
    total = len(jobs)
    processed = sum(job.status in FINISHED_STATUSES for job in jobs)
    failed = sum(job.status == JobStatus.FAILED for job in jobs)
    succeeded = sum(job.status in {JobStatus.SUCCEEDED, JobStatus.NOT_RECOGNIZED} for job in jobs)

    batch.total_files = total
    batch.processed_files = processed
    batch.succeeded_files = succeeded
    batch.failed_files = failed

    now = datetime.now(UTC)
    if processed == total:
        if failed == 0:
            batch.status = BatchStatus.COMPLETED
        elif succeeded == 0:
            batch.status = BatchStatus.FAILED
        else:
            batch.status = BatchStatus.COMPLETED_WITH_ERRORS
        batch.finished_at = now
    elif processed > 0 or any(job.status == JobStatus.RUNNING for job in jobs):
        batch.status = BatchStatus.RUNNING
        batch.started_at = batch.started_at or now
        batch.finished_at = None
    else:
        batch.status = BatchStatus.QUEUED
        batch.finished_at = None
    return batch


def create_import(
    session: Session,
    settings: Settings,
    user: User,
    files: list[tuple[str, bytes]],
    idempotency_key: str | None = None,
) -> tuple[ImportBatch, list[ImportFileResult]]:
    """Reçoit un ou plusieurs fichiers. Un fichier refusé ou déjà connu n'arrête pas les autres."""
    if idempotency_key:
        existing = session.scalar(
            select(ImportBatch).where(ImportBatch.idempotency_key == idempotency_key)
        )
        if existing is not None:  # même requête rejouée : aucun doublon
            replay = [
                ImportFileResult(
                    filename=job.document.original_filename,
                    outcome=FileOutcome.DUPLICATE,
                    job_id=job.id,
                )
                for job in existing.jobs
            ]
            return existing, replay

    batch = ImportBatch(
        created_by_id=user.id,
        status=BatchStatus.QUEUED,
        idempotency_key=idempotency_key,
    )
    session.add(batch)
    session.flush()

    results: list[ImportFileResult] = []
    for filename, data in files:
        safe_name = Path(filename).name[:255] or "document"
        try:
            media_type, extension, kind = inspect_file(data, settings.max_upload_bytes)
        except FileRejected as exc:
            results.append(
                ImportFileResult(filename=safe_name, outcome=FileOutcome.REJECTED, reason=str(exc))
            )
            continue

        sha256 = sha256_of(data)
        known = _find_job(session, sha256)
        if known is not None:
            results.append(
                ImportFileResult(filename=safe_name, outcome=FileOutcome.DUPLICATE, job_id=known.id)
            )
            continue

        try:
            with session.begin_nested():  # point de sauvegarde : un conflit n'annule pas le reste
                storage_key = _store_file(settings, sha256, extension, data)
                document = DocumentSource(
                    uploaded_by_id=user.id,
                    original_filename=safe_name,
                    media_type=media_type,
                    kind=kind,
                    status=DocumentStatus.RECEIVED,
                    size_bytes=len(data),
                    sha256=sha256,
                    storage_key=storage_key,
                    is_temporary=False,
                )
                session.add(document)
                session.flush()
                job = ProcessingJob(
                    batch_id=batch.id,
                    document_id=document.id,
                    requested_by_id=user.id,
                    job_type=JobType.MEMORY_IMPORT,
                    status=JobStatus.QUEUED,
                    progress=0,
                    idempotency_key=job_idempotency_key(sha256),
                )
                session.add(job)
                session.flush()
        except IntegrityError:  # deux envois simultanés du même fichier
            known = _find_job(session, sha256)
            results.append(
                ImportFileResult(
                    filename=safe_name,
                    outcome=FileOutcome.DUPLICATE,
                    job_id=known.id if known else None,
                )
            )
            continue

        results.append(
            ImportFileResult(filename=safe_name, outcome=FileOutcome.ACCEPTED, job_id=job.id)
        )

    session.refresh(batch)
    refresh_batch(session, batch)
    return batch, results










@dataclass
class ProcessingOutput:
    """Ce que l'IA (axe 1, via ai-service) renvoie pour un document."""

    decision: str  # "memoire" | "a_verifier" | "autre"
    scores: dict[str, Any] = field(default_factory=dict)
    zones: list[dict[str, Any]] = field(default_factory=list)
    fields_raw: dict[str, Any] = field(default_factory=dict)
    # titre, auteurs (liste), encadrants (liste), annee : None / [] si non lu (RG06)
    fields: dict[str, Any] = field(default_factory=dict)


# Un « processeur » reçoit le chemin du fichier et renvoie un ProcessingOutput.
# Le vrai (appel à ai-service) viendra de Marlone ; en attendant, stub_processor.
Processor = Callable[[Path], ProcessingOutput]


def stub_processor(path: Path) -> ProcessingOutput:
    """Modèle factice : aucun champ lu, la fiche est à vérifier (cf. mécanisme n°1 du cahier §10.1)."""
    return ProcessingOutput(
        decision="a_verifier",
        scores={"fusion": None},
        fields={"titre": None, "auteurs": [], "encadrants": [], "annee": None},
    )


class JobNotRetryable(ValueError):
    """Seul un traitement échoué ou annulé peut être relancé."""


def normalize_name(name: str) -> str:
    decomposed = unicodedata.normalize("NFKD", name)
    without_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(without_accents.casefold().split())


def _create_memory(session: Session, fields: dict[str, Any]) -> Memory:
    """Crée la fiche « à vérifier ». Un champ non lu reste vide, jamais inventé (RG06)."""
    year_text = str(fields.get("annee") or "")
    memory = Memory(
        theme=fields.get("titre") or "",
        year=int(year_text) if year_text.isdigit() else None,
        publication_status=PublicationStatus.NEEDS_REVIEW,
        review_status=ReviewStatus.NOT_REVIEWED,
    )
    session.add(memory)
    session.flush()

    for participant_type, key in (
        (ParticipantType.AUTHOR, "auteurs"),
        (ParticipantType.SUPERVISOR, "encadrants"),
    ):
        seen: set[str] = set()
        for position, name in enumerate(fields.get(key) or []):  # RG05 : une personne par ligne
            normalized = normalize_name(name)
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            person = session.scalar(select(Person).where(Person.normalized_name == normalized))
            if person is None:
                person = Person(full_name=name.strip(), normalized_name=normalized)
                session.add(person)
                session.flush()
            session.add(
                MemoryParticipant(
                    memory_id=memory.id,
                    person_id=person.id,
                    participant_type=participant_type,
                    position=position,
                    source_text=name,
                )
            )
    session.flush()
    return memory


def _save_result(
    session: Session, job: ProcessingJob, document: DocumentSource, output: ProcessingOutput
) -> None:
    session.add(
        ExtractionResult(
            job_id=job.id,
            document_id=document.id,
            classification_scores=output.scores,
            zones=output.zones,
            fields_raw=output.fields_raw,
            fields_normalized=output.fields,
        )
    )
    job.progress = 100
    job.finished_at = datetime.now(UTC)
    if output.decision == "autre":  # facture, article... : classé « autre », pas de fiche
        job.status = JobStatus.NOT_RECOGNIZED
        document.status = DocumentStatus.REJECTED
        return
    memory = _create_memory(session, output.fields)
    document.memory_id = memory.id
    document.status = DocumentStatus.READY
    job.status = JobStatus.SUCCEEDED


def run_job(
    session: Session, settings: Settings, job_id: UUID, processor: Processor
) -> ProcessingJob:
    """Exécute un traitement. Une erreur est enregistrée sur ce traitement et n'arrête jamais le lot."""
    job = session.get(ProcessingJob, job_id)
    if job is None:
        raise LookupError(f"Traitement introuvable : {job_id}")
    if job.status != JobStatus.QUEUED:  # déjà traité ou en cours : on ne refait rien (idempotence)
        return job

    document = job.document
    job.status = JobStatus.RUNNING
    job.progress = 10
    job.started_at = datetime.now(UTC)
    job.error_code = None
    job.error_message = None
    job.model_versions = {"processor": getattr(processor, "__name__", "custom")}
    session.flush()

    try:
        with session.begin_nested():  # si ça échoue, rien de partiel n'est conservé
            output = processor(settings.storage_root / document.storage_key)
            _save_result(session, job, document, output)
    except Exception as exc:  # noqa: BLE001 - isolation volontaire : un échec ne casse pas le lot
        job.status = JobStatus.FAILED
        job.progress = 0
        job.error_code = type(exc).__name__[:80]
        job.error_message = str(exc)[:1000]
        job.finished_at = datetime.now(UTC)

    if job.batch is not None:
        refresh_batch(session, job.batch)
    return job


def run_batch(
    session: Session, settings: Settings, batch_id: UUID, processor: Processor
) -> ImportBatch:
    """Traite tous les traitements en attente d'un lot, un par un.

    Exception à la règle « pas de commit » : on valide après chaque traitement
    pour que l'état d'avancement soit visible pendant l'exécution.
    """
    batch = session.get(ImportBatch, batch_id)
    if batch is None:
        raise LookupError(f"Lot introuvable : {batch_id}")
    job_ids = list(
        session.scalars(
            select(ProcessingJob.id).where(
                ProcessingJob.batch_id == batch_id, ProcessingJob.status == JobStatus.QUEUED
            )
        )
    )
    for job_id in job_ids:
        run_job(session, settings, job_id, processor)
        session.commit()
    refresh_batch(session, batch)
    session.commit()
    return batch


def retry_job(session: Session, job_id: UUID) -> ProcessingJob:
    """Remet un traitement échoué en file d'attente (reprise sans doublon)."""
    job = session.get(ProcessingJob, job_id)
    if job is None:
        raise LookupError(f"Traitement introuvable : {job_id}")
    if job.status not in {JobStatus.FAILED, JobStatus.CANCELLED}:
        raise JobNotRetryable("Seul un traitement échoué ou annulé peut être relancé.")

    if job.extraction_result is not None:
        session.delete(job.extraction_result)
    job.status = JobStatus.QUEUED
    job.progress = 0
    job.error_code = None
    job.error_message = None
    job.started_at = None
    job.finished_at = None
    session.flush()
    if job.batch is not None:
        refresh_batch(session, job.batch)
    return job


# Un traitement « en cours » depuis plus longtemps que ce délai est considéré comme
# abandonné (serveur arrêté ou planté en plein travail).
STALE_AFTER = timedelta(minutes=10)


def requeue_stale_jobs(
    session: Session, batch_id: UUID, stale_after: timedelta = STALE_AFTER
) -> int:
    """Remet en file les traitements abandonnés d'un lot (reprise après interruption, RG10).

    Les traitements déjà terminés ne sont jamais touchés : aucun doublon.
    Renvoie le nombre de traitements remis en file.
    """
    limit = datetime.now(UTC) - stale_after
    running = session.scalars(
        select(ProcessingJob).where(
            ProcessingJob.batch_id == batch_id, ProcessingJob.status == JobStatus.RUNNING
        )
    ).all()

    requeued = 0
    for job in running:
        started = job.started_at
        if started is not None and started.tzinfo is None:  # SQLite renvoie des dates naïves
            started = started.replace(tzinfo=UTC)
        if started is not None and started > limit:
            continue  # démarré récemment : probablement encore en cours
        if job.extraction_result is not None:
            session.delete(job.extraction_result)
        job.status = JobStatus.QUEUED
        job.progress = 0
        job.error_code = None
        job.error_message = None
        job.started_at = None
        job.finished_at = None
        requeued += 1

    session.flush()
    batch = session.get(ImportBatch, batch_id)
    if batch is not None:
        refresh_batch(session, batch)
    return requeued