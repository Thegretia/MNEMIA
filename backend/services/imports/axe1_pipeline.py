"""Adapter between the backend import worker and the public Axe 1 service contract."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import httpx

from backend.core.config import Settings, get_settings


class Axe1Unavailable(RuntimeError):
    """Axe 1 is not installed, not configured, or temporarily unavailable."""


def _axe1_root() -> Path:
    # The worker image copies the package here; this is also the repository path locally.
    return Path(__file__).resolve().parents[3] / "ai-service" / "axe1"


def _validate_result(result: Any, expected_version: str) -> dict[str, Any]:
    if not isinstance(result, dict) or result.get("contract_version") != "1.0":
        raise Axe1Unavailable("Axe 1 a renvoyé un contrat de résultat absent ou non pris en charge.")
    if result.get("status") not in {"succeeded", "not_recognized", "failed"}:
        raise Axe1Unavailable("Axe 1 a renvoyé un statut inconnu.")
    if not isinstance(result.get("model_versions"), dict):
        raise Axe1Unavailable("Axe 1 n’a pas indiqué les versions de modèles utilisées.")
    if not isinstance(result.get("extraction"), dict):
        raise Axe1Unavailable("Axe 1 n’a pas renvoyé le bloc d’extraction attendu.")
    version = result["model_versions"].get("pipeline")
    # The pipeline may switch to its documented fallback, so accept that version when
    # the service identifies it explicitly as a fallback.
    if version != expected_version and not result["model_versions"].get("fallback_used"):
        raise Axe1Unavailable("La version de modèle renvoyée par Axe 1 ne correspond pas à la version demandée.")
    if result["status"] == "succeeded" and not isinstance(result.get("memory"), dict):
        raise Axe1Unavailable("Axe 1 a classé le document comme mémoire sans proposer de fiche.")
    return result


def _analyze_remote(
    path: Path,
    *,
    doc_id: str,
    model_version: str,
    programs: list[dict[str, str]],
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
                data={
                    "doc_id": doc_id,
                    "model_version": model_version,
                    "programs_json": json.dumps(programs, ensure_ascii=False),
                },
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
    return _validate_result(result, model_version)


def analyze_pdf(
    path: Path,
    *,
    doc_id: str,
    model_version: str,
    programs: list[dict[str, str]] | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Process a PDF through ``mnemia_axe1.get_service()`` or its authenticated HTTP adapter."""
    settings = settings or get_settings()
    available_programs = programs or []
    if settings.axe1_service_url:
        return _analyze_remote(
            path,
            doc_id=doc_id,
            model_version=model_version,
            programs=available_programs,
            settings=settings,
        )

    root = _axe1_root()
    if not root.is_dir():
        raise Axe1Unavailable(f"Le code Axe 1 est absent du worker ({root}).")
    root_text = str(root)
    if root_text not in sys.path:
        sys.path.insert(0, root_text)
    try:
        import torch
        from mnemia_axe1 import TechnicalError, get_service
    except Exception as error:
        raise Axe1Unavailable(
            f"Impossible de charger le service Axe 1 ({type(error).__name__})."
        ) from error
    try:
        torch.set_num_threads(1)
        service = get_service(model_version)
        result = service.process(
            path,
            filename=path.name,
            identifier=doc_id,
            programs=available_programs,
        )
    except TechnicalError as error:
        raise Axe1Unavailable("Le service Axe 1 n’a pas pu traiter le document.") from error
    except (OSError, KeyError, RuntimeError, ValueError) as error:
        raise Axe1Unavailable(f"Impossible de charger ou d’exécuter Axe 1 ({type(error).__name__}).") from error
    return _validate_result(result, model_version)
