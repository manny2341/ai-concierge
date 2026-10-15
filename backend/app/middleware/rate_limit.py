"""Sliding-window rate limiter backed by Redis.

Applied to public (unauthenticated) endpoints. Keyed by (path prefix, IP).
Chat message sends are keyed more tightly by session token so a single guest
can't flood the LLM even if their IP is shared.

Redis is the fail-open dependency here — if it's unreachable we let the request
through and log a warning rather than dropping legitimate traffic.
"""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import redis.asyncio as redis_async
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings
from app.logging_config import get_logger

_log = get_logger("rate_limit")


@dataclass
class Rule:
    prefix: str  # path prefix this rule applies to
    per_ip_per_min: int  # ceiling per IP + minute
    per_token_per_min: int | None = None  # optional tighter ceiling per session token


# Order matters — first match wins.
_RULES: list[Rule] = [
    Rule(prefix="/api/v1/tenants/widget-installations", per_ip_per_min=30),
    Rule(prefix="/api/v1/chat/session", per_ip_per_min=20),
    Rule(prefix="/api/v1/chat/", per_ip_per_min=60, per_token_per_min=15),
    Rule(prefix="/api/v1/auth/signup", per_ip_per_min=5),
    Rule(prefix="/api/v1/auth/login", per_ip_per_min=15),
    Rule(prefix="/api/v1/invites/accept", per_ip_per_min=10),
    Rule(prefix="/api/v1/invites/lookup", per_ip_per_min=30),
]


class _RedisPool:
    _client: redis_async.Redis[bytes] | None = None

    @classmethod
    async def get(cls) -> redis_async.Redis[bytes] | None:
        if cls._client is None:
            try:
                cls._client = redis_async.from_url(
                    str(get_settings().redis_url),
                    encoding="utf-8",
                    decode_responses=False,
                )
            except Exception:
                return None
        return cls._client


def _client_ip(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for") or req.headers.get("x-real-ip")
    if fwd:
        return fwd.split(",")[0].strip()
    return req.client.host if req.client else "unknown"


async def _bump(key: str, limit: int) -> bool:
    """Increment ``key`` with a 60-second TTL. Returns True if still within limit."""
    r = await _RedisPool.get()
    if r is None:
        return True  # fail open
    try:
        # Atomic pipeline: INCR, EXPIRE (only if we just created it).
        pipe = r.pipeline()
        pipe.incr(key)
        pipe.expire(key, 60)
        count, _ = await pipe.execute()
    except Exception as e:
        _log.warning("rate_limit.redis_error", key=key, error=str(e))
        return True
    return int(count) <= limit


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        path = request.url.path
        rule = next((r for r in _RULES if path.startswith(r.prefix)), None)
        if rule is None:
            return await call_next(request)

        window = int(time.time() // 60)
        ip = _client_ip(request)
        ok_ip = await _bump(f"rl:{rule.prefix}:ip:{ip}:{window}", rule.per_ip_per_min)
        if not ok_ip:
            return _rate_limited("too many requests from your IP")

        if rule.per_token_per_min is not None:
            token = request.headers.get("x-chat-session-token", "")
            if token:
                ok_tok = await _bump(
                    f"rl:{rule.prefix}:tok:{token}:{window}", rule.per_token_per_min
                )
                if not ok_tok:
                    return _rate_limited("too many requests on this chat session")

        return await call_next(request)


def _rate_limited(detail: str) -> Response:
    import json

    body = json.dumps({"detail": detail}).encode()
    return Response(
        content=body,
        status_code=429,
        headers={"Content-Type": "application/json", "Retry-After": "60"},
    )
