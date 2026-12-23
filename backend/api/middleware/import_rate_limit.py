"""Reject excessive PDF-import requests before FastAPI parses multipart bodies."""

from __future__ import annotations

from functools import partial
from typing import Any

import anyio.to_thread
from fastapi import HTTPException, Request
from starlette.responses import JSONResponse

from backend.core.config import Settings
from backend.services.rate_limit import enforce_rate_limit


class ImportIpRateLimitMiddleware:
    def __init__(self, app: Any, *, settings: Settings) -> None:
        self.app = app
        self.settings = settings

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") == "http" and scope.get("method") == "POST":
            path = scope.get("path", "")
            is_import = path in {
                "/api/v1/staff/imports/single",
                "/api/v1/staff/imports/batch",
            } or (
                path.startswith("/api/v1/staff/imports/jobs/") and path.endswith("/retry")
            )
            if is_import:
                try:
                    # Redis est synchrone : on le sort de la boucle d'événements pour ne bloquer
                    # aucune autre requête pendant l'aller-retour réseau (MED-8).
                    await anyio.to_thread.run_sync(
                        partial(
                            enforce_rate_limit,
                            Request(scope, receive=receive),
                            self.settings,
                            action="import",
                            ip_limit=self.settings.import_rate_limit_per_ip,
                            window_seconds=self.settings.import_rate_window_seconds,
                        )
                    )
                except HTTPException as exc:
                    response = JSONResponse(
                        status_code=exc.status_code,
                        content={"detail": exc.detail},
                        headers=exc.headers,
                    )
                    await response(scope, receive, send)
                    return

        await self.app(scope, receive, send)
