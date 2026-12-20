"""Celery worker configuration for background PDF import validation."""

from celery import Celery

from backend.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "mnemia",
    broker=settings.active_celery_broker_url,
    include=["backend.services.imports.tasks"],
)
celery_app.conf.update(
    accept_content=["json"],
    task_serializer="json",
    result_serializer="json",
    task_ignore_result=True,
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"visibility_timeout": 3600},
    timezone="Africa/Douala",
    enable_utc=True,
)
