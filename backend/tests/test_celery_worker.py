import os
import socket
from uuid import uuid4

import pytest
from celery.contrib.testing.worker import start_worker
from kombu.exceptions import OperationalError

from backend.celery_app import create_celery_app
from backend.core.config import CelerySettings


def check_round_trip(broker_url: str, result_backend: str) -> None:
    application = create_celery_app(
        CelerySettings(
            _env_file=None,
            redis_url=broker_url,
            celery_result_backend=result_backend,
        )
    )
    # Une file propre au test : aucune purge des files ou données existantes.
    application.conf.task_default_queue = f"mnemia.test.{uuid4().hex}"
    application.loader.import_default_modules()
    try:
        with start_worker(
            application,
            pool="solo",
            concurrency=1,
            perform_ping_check=False,
            shutdown_timeout=15,
        ):
            result = application.send_task("mnemia.ping")
            try:
                assert result.get(timeout=10) == "pong"
            finally:
                result.forget()
            # Le consommateur doit refuser pickle sans arrêter le worker.
            # Le message JSON suivant sert de barrière dans cette file FIFO.
            rejected = application.send_task("mnemia.ping", serializer="pickle")
            following = application.send_task("mnemia.ping")
            try:
                assert following.get(timeout=10) == "pong"
                assert rejected.state == "PENDING"
            finally:
                following.forget()
                rejected.forget()
    finally:
        application.close()


def test_worker_executes_a_registered_task_through_the_broker():
    # Vrai worker Celery, sans mode eager ni appel direct de la fonction.
    check_round_trip("memory://", "cache+memory://")


def test_worker_configuration_is_independent_of_api_credentials(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.delenv("SEED_SUPERADMIN_PASSWORD", raising=False)
    application = create_celery_app(
        CelerySettings(
            _env_file=None,
            redis_url="memory://",
            celery_result_backend="cache+memory://",
        )
    )
    try:
        application.loader.import_default_modules()
        assert "mnemia.ping" in application.tasks
    finally:
        application.close()


def test_redis_broker_and_result_backend_round_trip():
    redis_url = os.environ.get("TEST_REDIS_URL")
    if not redis_url:
        pytest.skip("TEST_REDIS_URL non défini : aller-retour Redis non vérifié.")
    check_round_trip(redis_url, redis_url)


def test_unavailable_redis_reports_a_publication_failure():
    # Réserver un port sans écouter garantit un refus de connexion sans
    # dépendre d'un port fixe ni arrêter le Redis utilisé par d'autres tests.
    with socket.socket() as unavailable:
        unavailable.bind(("127.0.0.1", 0))
        port = unavailable.getsockname()[1]
        application = create_celery_app(
            CelerySettings(
                _env_file=None,
                redis_url=f"redis://127.0.0.1:{port}/0",
                celery_result_backend="cache+memory://",
            )
        )
        try:
            with pytest.raises(OperationalError):
                application.send_task("mnemia.ping", retry=False)
        finally:
            application.close()
