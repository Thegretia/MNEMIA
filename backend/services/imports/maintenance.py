"""Entretien des imports : jobs RUNNING perdus et PDF rejetés encore stockés (MED-12).

* Un worker tué (mémoire, redéploiement) laisse son job en RUNNING pour toujours : le lot ne se termine
  jamais. ``recover_stale_jobs`` le passe en échec, avec un message lisible.
* Un PDF rejeté n'a plus d'utilité : ``purge_rejected_pdfs`` supprime le fichier privé après un délai et
  garde la ligne en base (traçabilité). ``expires_at`` marque les fichiers déjà purgés.

Lancement : ``python -m backend.services.imports.maintenance`` (au démarrage du conteneur, ou en tâche planifiée).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.db.models.ingestion import DocumentSource, ProcessingJob
from backend.db.session import get_session_factory
from backend.domain.enums import DocumentStatus, JobStatus
from backend.services.imports.service import _sync_batch_status
from backend.storage.private import StorageError, delete_private_file

logger = logging.getLogger(__name__)

STALE_ERROR_CODE = "job_interrupted"
STALE_ERROR_MESSAGE = "Le traitement a été interrompu avant la fin. Relancez l’import de ce fichier."
PURGE_BATCH_SIZE = 200


def recover_stale_jobs(session: Session, settings: Settings, now: datetime | None = None) -> int:
    """Passe en échec les jobs RUNNING trop anciens ; renvoie leur nombre. L'appelant valide la transaction."""
    now = now or datetime.now(UTC)
    cutoff = now - timedelta(seconds=settings.import_job_stale_seconds)
    jobs = session.scalars(
        select(ProcessingJob)
        .where(
            ProcessingJob.status == JobStatus.RUNNING,
            ProcessingJob.started_at.is_not(None),
            ProcessingJob.started_at < cutoff,
        )
        .with_for_update(skip_locked=True)
    ).all()
    for job in jobs:
        job.status = JobStatus.FAILED
        job.progress = 100
        job.error_code = STALE_ERROR_CODE
        job.error_message = STALE_ERROR_MESSAGE
        job.finished_at = now
        job.document.status = DocumentStatus.REJECTED
    session.flush()
    for batch_id in {job.batch_id for job in jobs}:
        _sync_batch_status(session, batch_id)
    return len(jobs)


def purge_rejected_pdfs(session: Session, settings: Settings, now: datetime | None = None) -> int:
    """Supprime du stockage les PDF rejetés depuis plus de ``rejected_pdf_retention_days`` jours."""
    now = now or datetime.now(UTC)
    cutoff = now - timedelta(days=settings.rejected_pdf_retention_days)
    documents = session.scalars(
        select(DocumentSource)
        .where(
            DocumentSource.status == DocumentStatus.REJECTED,
            DocumentSource.expires_at.is_(None),
            DocumentSource.updated_at < cutoff,
        )
        .order_by(DocumentSource.updated_at)
        .limit(PURGE_BATCH_SIZE)
    ).all()
    purged = 0
    for document in documents:
        try:
            delete_private_file(settings.storage_root, document.storage_key, settings)
        except (OSError, StorageError):
            logger.exception("Suppression impossible du PDF rejeté %s ; nouvel essai au prochain passage.", document.id)
            continue
        document.expires_at = now
        purged += 1
    return purged


def run_maintenance(settings: Settings | None = None) -> dict[str, int]:
    settings = settings or get_settings()
    with get_session_factory().begin() as session:
        recovered = recover_stale_jobs(session, settings)
    with get_session_factory().begin() as session:
        purged = purge_rejected_pdfs(session, settings)
    return {"jobs_recovered": recovered, "pdfs_purged": purged}


if __name__ == "__main__":  # pragma: no cover - lancé par l'entrypoint
    logging.basicConfig(level=logging.INFO)
    logger.info("Maintenance des imports : %s", run_maintenance())
