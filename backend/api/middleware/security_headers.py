"""En-têtes de sécurité de l'API (HSTS, CSP, nosniff, Referrer-Policy), posés sur toutes les réponses HTTP.

Le frontend (Vercel) relaie ``/api/*`` vers cette API, mais l'API peut aussi être jointe directement :
ses réponses portent donc leurs propres en-têtes, sans dépendre de ceux de ``vercel.json``.

* HSTS seulement quand les cookies sont ``Secure`` (c'est-à-dire derrière HTTPS) ;
* CSP ``default-src 'none'`` pour le JSON ; pour le PDF affiché dans le lecteur (``<iframe>``),
  seul ``frame-ancestors`` limite l'intégration aux origines du frontend ;
* ni CSP ni ``X-Frame-Options`` sur la documentation interactive, qui charge ses scripts.
"""

from __future__ import annotations

from typing import Any

from backend.core.config import Settings

DOC_PATHS = ("/docs", "/redoc", "/openapi.json")
HSTS = "max-age=31536000; includeSubDomains"


class SecurityHeadersMiddleware:
    def __init__(self, app: Any, *, settings: Settings) -> None:
        self.app = app
        origins = " ".join(settings.cors_origin_list)
        self.framing = f"frame-ancestors 'self' {origins}".strip()
        self.hsts = settings.auth_cookie_secure

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        is_doc = scope.get("path", "").startswith(DOC_PATHS)

        async def send_with_headers(message: dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                present = {name.lower() for name, _ in headers}
                content_type = next((v for n, v in headers if n.lower() == b"content-type"), b"")
                additions = {
                    b"x-content-type-options": b"nosniff",
                    b"referrer-policy": b"no-referrer",
                }
                if self.hsts:
                    additions[b"strict-transport-security"] = HSTS.encode()
                if not is_doc:
                    if content_type.startswith(b"application/pdf"):
                        additions[b"content-security-policy"] = self.framing.encode()
                    else:
                        additions[b"content-security-policy"] = b"default-src 'none'; frame-ancestors 'none'"
                for name, value in additions.items():
                    if name not in present:
                        headers.append((name, value))
            await send(message)

        await self.app(scope, receive, send_with_headers)
