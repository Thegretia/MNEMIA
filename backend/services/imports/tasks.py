"""Celery task entry points for asynchronous document imports."""

from __future__ import annotations

import logging
from uuid import UUID

from celery.signals import worker_ready
from sqlalchemy import select

from backend.core.config import get_settings
from backend.db.models.ingestion import ProcessingJob
from backend.db.session import get_session_factory
from backend.domain.enums import JobStatus, JobType
from backend.services.imports.maintenance import run_maintenance
from backend.services.imports.service import process_import_job, record_worker_error
from backend.worker import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="mnemia.imports.validate_pdf",
    max_retries=3,
    default_retry_delay=10,
    acks_late=True,
    reject_on_worker_lost=True,
)
def validate_import_pdf(self, job_id: str) -> None:
    """Validate one stored PDF and create an empty reviewable catalogue record."""
    parsed_id = UUID(job_id)
    try:
        process_import_job(parsed_id, get_settings())
    except Exception as error:
        logger.exception("Échec technique du job d’import %s.", job_id)
        final = self.request.retries >= self.max_retries
        record_worker_error(parsed_id, final=final)
        if final:
            return
        raise self.retry(
            exc=error,
            countdown=min(10 * (self.request.retries + 1), 60),
        )


@worker_ready.connect
def resume_queued_imports(**_kwargs) -> None:
    """Re-publish DB jobs left queued if the API stopped between commit and enqueue."""
    try:
        logger.info("Entretien des imports au démarrage : %s", run_maintenance())
    except Exception:
        logger.exception("Entretien des imports impossible au démarrage du worker.")
    factory = get_session_factory()
    with factory() as session:
        job_ids = list(
            session.scalars(
                select(ProcessingJob.id)
                .where(
                    ProcessingJob.job_type == JobType.MEMORY_IMPORT,
                    ProcessingJob.status == JobStatus.QUEUED,
                )
                .order_by(ProcessingJob.created_at, ProcessingJob.id)
            ).all()
        )
    for job_id in job_ids:
        try:
            validate_import_pdf.delay(str(job_id))
        except Exception:
            logger.exception("Impossible de reprendre le job d’import %s au démarrage.", job_id)
