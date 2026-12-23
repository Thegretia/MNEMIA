"""LOW-2 : l'API pose ses propres en-têtes de sécurité (HSTS, CSP, nosniff)."""

from backend.core.config import Settings


def test_json_responses_carry_security_headers(client):
    response = client.get("/health/ready")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"
    assert "strict-transport-security" not in response.headers  # cookies non Secure : pas de HTTPS


def test_hsts_only_over_https_and_pdf_may_only_be_framed_by_the_frontend():
    import anyio

    from backend.api.middleware.security_headers import SecurityHeadersMiddleware

    settings = Settings(
        app_env="test",
        jwt_secret_key="unit-test-secret-not-used-outside-the-test-suite-2026",
        auth_cookie_secure=True,
        cors_origins="https://app.example.org",
    )
    sent: list[dict] = []

    async def app(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/pdf")]})
        await send({"type": "http.response.body", "body": b""})

    async def collect(message):
        sent.append(message)

    async def run(path):
        await SecurityHeadersMiddleware(app, settings=settings)({"type": "http", "path": path, "headers": []}, None, collect)

    anyio.run(run, "/api/v1/memoires/x/pdf")
    headers = dict(sent[0]["headers"])
    assert headers[b"strict-transport-security"].startswith(b"max-age=")
    assert headers[b"content-security-policy"] == b"frame-ancestors 'self' https://app.example.org"

    sent.clear()
    anyio.run(run, "/docs")
    assert b"content-security-policy" not in dict(sent[0]["headers"])
