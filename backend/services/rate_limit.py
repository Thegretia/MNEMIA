"""Distributed fixed-window request limits backed by the existing Redis service."""

from __future__ import annotations

from functools import lru_cache
from hmac import new as hmac_new
from ipaddress import ip_address, ip_network
from typing import Any

from fastapi import HTTPException, Request, status

from backend.core.config import Settings


@lru_cache(maxsize=8)
def _redis_client(redis_url: str) -> Any:
    # Import lazily so CLI jobs that do not use rate limits do not need a live Redis.
    from redis import Redis

    return Redis.from_url(redis_url, socket_connect_timeout=2, socket_timeout=2)


def check_redis(settings: Settings) -> None:
    """Raise when Redis cannot answer, for readiness probes and rate limits."""
    _redis_client(settings.redis_url).ping()


_INCREMENT_WITH_TTL = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return {count, redis.call('TTL', KEYS[1])}
"""


def _bucket_key(settings: Settings, action: str, dimension: str, value: str) -> str:
    secret = settings.jwt_secret_key.get_secret_value().encode("utf-8")
    digest = hmac_new(secret, value.strip().casefold().encode("utf-8"), "sha256").hexdigest()
    return f"mnemia:rate:v1:{action}:{dimension}:{digest}"


def _require_trusted_proxy(request: Request, settings: Settings) -> None:
    """Refuse CF-Connecting-IP quand la requête ne vient pas d'un proxy déclaré (TRUSTED_PROXY_CIDRS).

    Sans plages configurées, l'en-tête reste accepté tel quel (comportement historique).
    """
    cidrs = settings.trusted_proxy_cidr_list
    if not cidrs:
        return
    peer = request.client.host if request.client is not None else ""
    try:
        peer_ip = ip_address(peer)
    except ValueError:
        peer_ip = None
    if peer_ip is None or not any(peer_ip in ip_network(cidr, strict=False) for cidr in cidrs):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="L’adresse IP validée par le proxy est indisponible.",
            headers={"Retry-After": "5"},
        )


def enforce_rate_limit(
    request: Request,
    settings: Settings,
    *,
    action: str,
    ip_limit: int | None,
    subject: str | None = None,
    subject_limit: int | None = None,
    window_seconds: int,
) -> None:
    """Limit by trusted ASGI client IP and optionally a normalized user identifier.

    Render's ``CF-Connecting-IP`` value is accepted only when explicitly selected
    in settings. The API never uses the client-controlled leftmost X-Forwarded-For
    value for rate-limit identity.
    """
    if not settings.rate_limit_enabled or settings.app_env == "test":
        return

    if settings.rate_limit_client_ip_header == "cf-connecting-ip":
        _require_trusted_proxy(request, settings)
        forwarded_ip = request.headers.get("cf-connecting-ip", "").strip()
        try:
            client_ip = str(ip_address(forwarded_ip))
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="L’adresse IP validée par le proxy est indisponible.",
                headers={"Retry-After": "5"},
            ) from exc
    else:
        client_ip = request.client.host if request.client is not None else "unknown-client"
    buckets: list[tuple[str, str, int]] = []
    if ip_limit is not None:
        buckets.append(("ip", client_ip, ip_limit))
    if subject and subject_limit is not None:
        buckets.append(("subject", subject, subject_limit))
    if not buckets:
        return

    try:
        redis = _redis_client(settings.redis_url)
        results = [
            (limit, redis.eval(
                _INCREMENT_WITH_TTL,
                1,
                _bucket_key(settings, action, dimension, value),
                window_seconds,
            ))
            for dimension, value, limit in buckets
        ]
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Le service de limitation des requêtes est temporairement indisponible.",
            headers={"Retry-After": "5"},
        ) from exc

    exceeded = [
        (limit, max(int(result[1]), 1))
        for limit, result in results
        if int(result[0]) > limit
    ]
    if exceeded:
        limit, retry_after = max(exceeded, key=lambda item: item[1])
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Trop de requêtes pour cette opération. Réessaie après le délai indiqué.",
            headers={
                "Retry-After": str(retry_after),
                "X-RateLimit-Limit": str(limit),
                "X-RateLimit-Remaining": "0",
            },
        )
