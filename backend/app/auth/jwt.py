"""JWT issuance + verification.

Runs in one of two modes based on config:

- **dev**: tokens are signed with DEV_JWT_SECRET (HS256) and verified locally.
  Suitable for local development and CI. NEVER enable in production.

- **supabase**: tokens are issued by Supabase Auth; this backend only verifies
  them by fetching the project's JWKS. Enabled when SUPABASE_JWKS_URL is set.

Both modes produce the same `TokenClaims` shape downstream.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any

import jwt
from jwt import PyJWKClient
from pydantic import BaseModel, Field

from app.config import get_settings


class TokenClaims(BaseModel):
    """Normalised claims used by the rest of the app."""

    sub: str  # subject — user id (Supabase uuid, or our internal user id in dev)
    email: str
    exp: int
    iat: int
    # Extra claims we attach in dev mode; Supabase claims live in raw JWT metadata.
    role: str | None = None
    tenant_id: str | None = None
    user_metadata: dict[str, Any] = Field(default_factory=dict)


def _is_supabase_mode() -> bool:
    return bool(get_settings().supabase_jwks_url)


@lru_cache
def _jwks_client() -> PyJWKClient:
    return PyJWKClient(get_settings().supabase_jwks_url)


def issue_dev_token(*, user_id: str, email: str, ttl_minutes: int | None = None) -> str:
    """Create a signed dev-mode JWT. Fails loudly in Supabase mode."""
    if _is_supabase_mode():
        raise RuntimeError(
            "issue_dev_token called in Supabase mode — tokens must come from Supabase"
        )

    settings = get_settings()
    now = datetime.now(tz=UTC)
    exp = now + timedelta(minutes=ttl_minutes or settings.dev_jwt_ttl_minutes)

    payload: dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "iss": "ai-concierge-dev",
        "aud": settings.supabase_jwt_audience,
    }
    return jwt.encode(payload, settings.dev_jwt_secret, algorithm="HS256")


def verify_token(token: str) -> TokenClaims:
    """Verify a JWT and return normalised claims. Raises jwt.PyJWTError on failure."""
    settings = get_settings()

    if _is_supabase_mode():
        signing_key = _jwks_client().get_signing_key_from_jwt(token).key
        payload = jwt.decode(
            token,
            signing_key,
            algorithms=["RS256", "ES256"],
            audience=settings.supabase_jwt_audience,
        )
    else:
        payload = jwt.decode(
            token,
            settings.dev_jwt_secret,
            algorithms=["HS256"],
            audience=settings.supabase_jwt_audience,
        )

    return TokenClaims(
        sub=str(payload["sub"]),
        email=payload["email"],
        exp=int(payload["exp"]),
        iat=int(payload["iat"]),
        user_metadata=dict(payload.get("user_metadata") or {}),
    )
