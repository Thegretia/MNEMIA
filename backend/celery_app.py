"""Application commune aux producteurs backend et au worker Celery."""

from celery import Celery

from backend.core.config import CelerySettings, get_celery_settings


def create_celery_app(settings: CelerySettings | None = None) -> Celery:
    settings = settings or get_celery_settings()
    application = Celery(
        "mnemia",
        broker=settings.redis_url,
        backend=settings.celery_result_backend,
        include=["backend.tasks.diagnostics"],
    )
    application.conf.update(
        accept_content=["json"],
        task_serializer="json",
        result_serializer="json",
        result_accept_content=["json"],
        task_default_queue="mnemia.backend",
        # Les états métier restent dans PostgreSQL. Seules les tâches qui le
        # demandent explicitement (comme le diagnostic) conservent un résultat.
        task_ignore_result=True,
        result_expires=3600,
        broker_connection_retry_on_startup=True,
        broker_connection_timeout=5,
        broker_transport_options={"socket_connect_timeout": 5, "socket_timeout": 5},
        task_publish_retry_policy={
            "max_retries": 3,
            "interval_start": 0,
            "interval_step": 0.5,
            "interval_max": 1,
        },
        redis_socket_connect_timeout=5,
        redis_socket_timeout=5,
        worker_prefetch_multiplier=1,
        timezone="Africa/Douala",
        enable_utc=True,
    )
    return application


celery_app = create_celery_app()
