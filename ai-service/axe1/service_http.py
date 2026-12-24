"""Authenticated HTTP adapter exposing the per-document Axe 1 pipeline."""

from __future__ import annotations

import hmac
import json
import logging
import math
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

logger = logging.getLogger("mnemia.axe1.service")

MODEL_VERSION = os.getenv("AXE1_MODEL_VERSION", "v1.2.0").strip()
SERVICE_TOKEN = os.getenv("AXE1_SERVICE_TOKEN", "").strip()
MAX_UPLOAD_BYTES = int(os.getenv("AXE1_MAX_UPLOAD_BYTES", str(50 * 1024 * 1024)))
_INFERENCE_LOCK = threading.Lock()
_DOC_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_MODEL_VERSION = re.compile(r"^v[0-9]+\.[0-9]+\.[0-9]+$")

app = FastAPI(
    title="MNEMIA Axe 1 Inference Service",
    description="Service interne d’analyse de PDF par le pipeline Axe 1.",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
)


class InferenceUnavailable(RuntimeError):
    """The published Axe 1 pipeline could not be loaded or executed."""


@app.middleware("http")
async def limit_inference_request_size(request: Request, call_next):
    if request.url.path == "/v1/analyze":
        raw_length = request.headers.get("content-length")
        if raw_length is not None:
            try:
                content_length = int(raw_length)
            except ValueError:
                content_length = 0
            # Allow a small multipart boundary/header overhead above the PDF limit.
            if content_length > MAX_UPLOAD_BYTES + 1024 * 1024:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "La requête dépasse la limite du service Axe 1."},
                )
    return await call_next(request)


def _load_runtime(version: str):
    try:
        from mnemia_axe1 import TechnicalError, get_service
    except Exception as error:
        raise InferenceUnavailable(
            f"Chargement des modèles Axe 1 {version} impossible ({type(error).__name__})."
        ) from error
    try:
        return get_service(version)
    except TechnicalError as error:
        raise InferenceUnavailable("Chargement Axe 1 indisponible.") from error
    except (OSError, KeyError, RuntimeError, ValueError) as error:
        raise InferenceUnavailable(
            f"Chargement des modèles Axe 1 {version} impossible ({type(error).__name__})."
        ) from error


def _json_safe(value: Any) -> Any:
    """Convert common NumPy scalar/array values into strict JSON primitives."""
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "tolist"):
        return _json_safe(value.tolist())
    if hasattr(value, "item"):
        return _json_safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _require_service_token(authorization: str | None) -> None:
    if len(SERVICE_TOKEN) < 32:
        raise HTTPException(status_code=503, detail="Jeton de service Axe 1 non configuré.")
    expected = f"Bearer {SERVICE_TOKEN}"
    if authorization is None or not hmac.compare_digest(
        authorization.encode("utf-8"), expected.encode("utf-8")
    ):
        raise HTTPException(status_code=401, detail="Authentification du service requise.")


@app.get("/health/live", include_in_schema=False)
def liveness() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/health/ready", include_in_schema=False)
def readiness() -> dict[str, str]:
    if len(SERVICE_TOKEN) < 32:
        raise HTTPException(status_code=503, detail="AXE1_SERVICE_TOKEN absent ou trop court.")
    if not _MODEL_VERSION.fullmatch(MODEL_VERSION):
        raise HTTPException(status_code=503, detail="AXE1_MODEL_VERSION invalide.")
    try:
        service = _load_runtime(MODEL_VERSION)
    except InferenceUnavailable as error:
        logger.error("Axe 1 readiness failed: %s", error)
        raise HTTPException(status_code=503, detail="Modèle Axe 1 indisponible.") from error
    return {"status": "ready", "model_version": service.info().get("pipeline", MODEL_VERSION)}


@app.post("/v1/analyze", include_in_schema=False)
def analyze_document(
    doc_id: str = Form(...),
    model_version: str = Form(...),
    programs_json: str = Form("[]"),
    file: UploadFile = File(...),
    authorization: str | None = Header(default=None),
) -> JSONResponse:
    _require_service_token(authorization)
    if not _DOC_ID.fullmatch(doc_id):
        raise HTTPException(status_code=422, detail="doc_id invalide.")
    if not _MODEL_VERSION.fullmatch(model_version):
        raise HTTPException(status_code=422, detail="model_version invalide.")
    if model_version != MODEL_VERSION:
        raise HTTPException(status_code=409, detail="Version Axe 1 différente de celle du service.")
    try:
        programs = json.loads(programs_json)
    except (TypeError, ValueError) as error:
        raise HTTPException(status_code=422, detail="Liste de filières invalide.") from error
    if (
        not isinstance(programs, list)
        or len(programs) > 500
        or any(
            not isinstance(program, dict)
            or not isinstance(program.get("code"), str)
            or not isinstance(program.get("name"), str)
            for program in programs
        )
    ):
        raise HTTPException(status_code=422, detail="Liste de filières invalide.")
    if file.content_type not in {"application/pdf", "application/octet-stream", None}:
        raise HTTPException(status_code=415, detail="Le service Axe 1 accepte uniquement un PDF.")
    if file.size is not None and file.size > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Le PDF dépasse la limite du service Axe 1.")

    if not _INFERENCE_LOCK.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="Une autre analyse Axe 1 est en cours; réessayez dans quelques secondes.",
            headers={"Retry-After": "15"},
        )
    try:
        with tempfile.TemporaryDirectory(prefix="mnemia-axe1-http-") as directory:
            pdf_path = Path(directory) / "document.pdf"
            total = 0
            prefix = bytearray()
            with pdf_path.open("xb") as output:
                while chunk := file.file.read(1024 * 1024):
                    total += len(chunk)
                    if total > MAX_UPLOAD_BYTES:
                        raise HTTPException(status_code=413, detail="Le PDF dépasse la limite du service Axe 1.")
                    if len(prefix) < 5:
                        prefix.extend(chunk[: 5 - len(prefix)])
                    output.write(chunk)
            if total == 0 or bytes(prefix) != b"%PDF-":
                raise HTTPException(status_code=415, detail="Le fichier reçu n’a pas une signature PDF valide.")

            try:
                service = _load_runtime(model_version)
                result = service.process(
                    pdf_path,
                    filename=file.filename or "document.pdf",
                    identifier=doc_id,
                    programs=programs,
                )
            except Exception as error:
                logger.exception("Échec inférence Axe 1 pour %s (%s).", doc_id, type(error).__name__)
                raise HTTPException(status_code=503, detail="L’analyse Axe 1 a échoué; le job peut être retenté.") from error
        return JSONResponse(content=_json_safe(result))
    finally:
        _INFERENCE_LOCK.release()
        file.file.close()
