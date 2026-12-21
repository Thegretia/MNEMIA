import asyncio
from types import SimpleNamespace

from fastapi import HTTPException
from pydantic import SecretStr
import pytest
from starlette.requests import Request

from backend.core.config import Settings
from backend.api.middleware.import_rate_limit import ImportIpRateLimitMiddleware
from backend.services import rate_limit


class FakeRedis:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}
        self.fail = False

    def eval(self, script: str, numkeys: int, key: str, ttl: int) -> list[int]:
        del script, numkeys
        if self.fail:
            raise OSError("redis offline")
        self.counts[key] = self.counts.get(key, 0) + 1
        return [self.counts[key], ttl]


def test_rate_limit_uses_shared_ip_bucket_and_returns_retry_after(monkeypatch: pytest.MonkeyPatch) -> None:
    redis = FakeRedis()
    monkeypatch.setattr(rate_limit, "_redis_client", lambda _url: redis)
    settings = Settings(_env_file=None, jwt_secret_key=SecretStr("test-secret"))
    request = SimpleNamespace(client=SimpleNamespace(host="192.0.2.8"))

    rate_limit.enforce_rate_limit(
        request, settings, action="login", ip_limit=2, window_seconds=60
    )
    rate_limit.enforce_rate_limit(
        request, settings, action="login", ip_limit=2, window_seconds=60
    )
    with pytest.raises(HTTPException) as caught:
        rate_limit.enforce_rate_limit(
            request, settings, action="login", ip_limit=2, window_seconds=60
        )

    assert caught.value.status_code == 429
    assert caught.value.headers["Retry-After"] == "60"
    assert caught.value.headers["X-RateLimit-Remaining"] == "0"


def test_rate_limit_fails_closed_when_redis_is_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    redis = FakeRedis()
    redis.fail = True
    monkeypatch.setattr(rate_limit, "_redis_client", lambda _url: redis)
    settings = Settings(_env_file=None)
    request = SimpleNamespace(client=SimpleNamespace(host="192.0.2.8"))

    with pytest.raises(HTTPException) as caught:
        rate_limit.enforce_rate_limit(
            request, settings, action="registration", ip_limit=1, window_seconds=60
        )

    assert caught.value.status_code == 503
    assert caught.value.headers["Retry-After"] == "5"


def test_disabled_rate_limits_do_not_connect_to_redis(monkeypatch: pytest.MonkeyPatch) -> None:
    def should_not_connect(_url: str) -> FakeRedis:
        raise AssertionError("Redis must not be contacted when limits are disabled")

    monkeypatch.setattr(rate_limit, "_redis_client", should_not_connect)
    settings = Settings(_env_file=None, rate_limit_enabled=False)
    request = SimpleNamespace(client=None)

    rate_limit.enforce_rate_limit(
        request, settings, action="import", ip_limit=1, window_seconds=60
    )


def test_render_ip_uses_cf_connecting_ip_and_rejects_missing_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    redis = FakeRedis()
    monkeypatch.setattr(rate_limit, "_redis_client", lambda _url: redis)
    settings = Settings(_env_file=None, rate_limit_client_ip_header="cf-connecting-ip")

    def make_request(headers: list[tuple[bytes, bytes]]) -> Request:
        return Request(
            {
                "type": "http",
                "method": "POST",
                "path": "/",
                "headers": headers,
                "client": ("127.0.0.1", 1234),
                "server": ("testserver", 80),
                "scheme": "http",
            }
        )

    request = make_request([(b"cf-connecting-ip", b"203.0.113.8")])
    rate_limit.enforce_rate_limit(
        request, settings, action="login", ip_limit=1, window_seconds=60
    )
    assert len(redis.counts) == 1

    with pytest.raises(HTTPException) as caught:
        rate_limit.enforce_rate_limit(
            make_request([]), settings, action="login", ip_limit=1, window_seconds=60
        )
    assert caught.value.status_code == 503


def test_import_middleware_limits_before_forwarding_multipart_to_fastapi(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    redis = FakeRedis()
    monkeypatch.setattr(rate_limit, "_redis_client", lambda _url: redis)
    settings = Settings(_env_file=None, import_rate_limit_per_ip=2)
    calls = 0

    async def app(scope: dict, receive: object, send: object) -> None:
        nonlocal calls
        calls += 1
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    middleware = ImportIpRateLimitMiddleware(app, settings=settings)
    statuses: list[int] = []

    async def receive() -> dict:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict) -> None:
        if message["type"] == "http.response.start":
            statuses.append(message["status"])

    async def make_request() -> None:
        await middleware(
            {
                "type": "http",
                "method": "POST",
                "path": "/api/v1/staff/imports/batch",
                "headers": [],
                "client": ("192.0.2.9", 1234),
                "server": ("testserver", 80),
                "scheme": "http",
            },
            receive,
            send,
        )

    asyncio.run(make_request())
    asyncio.run(make_request())
    asyncio.run(make_request())

    assert statuses == [200, 200, 429]
    assert calls == 2
