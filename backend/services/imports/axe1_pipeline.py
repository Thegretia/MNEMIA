"""Small adapter around the callable per-document entry point of Axe 1."""

from __future__ import annotations

import importlib
import sys
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import httpx

from backend.core.config import Settings, get_settings


class Axe1Unavailable(RuntimeError):
    """The Axe 1 source tree or its runtime dependencies are missing."""


def _axe1_root() -> Path:
    # In the worker image the two source trees are copied under /app. In local
    # development this resolves to the repository's ai-service/axe1 directory.
    return Path(__file__).resolve().parents[3] / "ai-service" / "axe1"


@lru_cache(maxsize=2)
def _load_runtime(version: str) -> tuple[Any, Any, Any]:
    root = _axe1_root()
    if not root.is_dir():
        raise Axe1Unavailable(f"Le code Axe 1 est absent du worker ({root}).")
    root_text = str(root)
    if root_text not in sys.path:
        sys.path.insert(0, root_text)
    try:
        config_module = importlib.import_module("commun.config")
        pipeline = importlib.import_module("integration_recette.pipeline")
        importlib.import_module("torch").set_num_threads(1)
        configuration = config_module.charger_configuration()
        models = pipeline.charger_version(configuration, version, source="publiee")
    except (ImportError, OSError, KeyError, RuntimeError, ValueError) as error:
        raise Axe1Unavailable(
            f"Impossible de charger les modèles Axe 1 {version}: {type(error).__name__}."
        ) from error
    return pipeline, configuration, models


def _analyze_remote(
    path: Path,
    *,
    doc_id: str,
    model_version: str,
    settings: Settings,
) -> dict[str, Any]:
    if not settings.axe1_service_url or not settings.axe1_service_token:
        raise Axe1Unavailable("Le service Axe 1 distant n’est pas configuré.")
    url = f"{settings.axe1_service_url.strip().rstrip('/')}/v1/analyze"
    timeout = httpx.Timeout(
        settings.axe1_service_timeout_seconds,
        connect=20,
        write=min(settings.axe1_service_timeout_seconds, 120),
        pool=20,
    )
    try:
        with path.open("rb") as pdf, httpx.Client(timeout=timeout) as client:
            response = client.post(
                url,
                headers={
                    "Authorization": f"Bearer {settings.axe1_service_token.get_secret_value().strip()}",
                    "Accept": "application/json",
                },
                data={"doc_id": doc_id, "model_version": model_version},
                files={"file": (path.name, pdf, "application/pdf")},
            )
    except httpx.TimeoutException as error:
        raise Axe1Unavailable("Le service Axe 1 distant a dépassé le délai d’analyse configuré.") from error
    except httpx.RequestError as error:
        raise Axe1Unavailable("Le service Axe 1 distant est inaccessible depuis le worker.") from error

    if response.status_code in {401, 403}:
        raise Axe1Unavailable("Le service Axe 1 distant a refusé le jeton de service.")
    if response.status_code == 409:
        raise Axe1Unavailable("La version Axe 1 demandée ne correspond pas à celle du service distant.")
    if response.status_code == 429:
        raise Axe1Unavailable("Le service Axe 1 distant est occupé; le job sera retenté.")
    if response.status_code >= 500:
        raise Axe1Unavailable(f"Le service Axe 1 distant a répondu HTTP {response.status_code}.")
    if response.status_code >= 400:
        raise Axe1Unavailable(f"Le service Axe 1 distant a rejeté le PDF (HTTP {response.status_code}).")
    try:
        result = response.json()
    except ValueError as error:
        raise Axe1Unavailable("Le service Axe 1 distant a renvoyé une réponse JSON invalide.") from error
    if not isinstance(result, dict) or not isinstance(result.get("prediction"), dict):
        raise Axe1Unavailable("La réponse du service Axe 1 ne respecte pas le contrat de résultat attendu.")
    return result


def analyze_pdf(
    path: Path,
    *,
    doc_id: str,
    model_version: str,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Run the same Axe 1 document processor used by ``integration_recette.pipeline``.

    ``doc_id`` is allocated and persisted by the backend before this call, so Celery
    retries always present the same MNM identifier to the pipeline.
    """
    settings = settings or get_settings()
    if settings.axe1_service_url:
        return _analyze_remote(
            path,
            doc_id=doc_id,
            model_version=model_version,
            settings=settings,
        )

    pipeline, configuration, models = _load_runtime(model_version)
    with TemporaryDirectory(prefix="mnemia-axe1-") as working_directory:
        return pipeline.traiter_document(
            doc_id,
            path,
            models,
            configuration,
            Path(working_directory),
            file=None,
        )
