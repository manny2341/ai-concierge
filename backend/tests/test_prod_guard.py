"""Production configuration guard (go-live Stage 1.1).

``auth/jwt.py`` picks its verification mode from ``supabase_jwks_url``: when that is
empty the backend verifies HS256 tokens signed with ``dev_jwt_secret``. That fallback
is correct locally and in CI, but shipping it to production means anyone who can read
the source can forge a token for any tenant. ``Settings`` must refuse to construct in
that state rather than boot and serve traffic.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.config import DEV_JWT_SECRET_DEFAULT, Settings

BASE = {
    "database_url": "postgresql+asyncpg://u:p@localhost:5432/db",
    "database_admin_url": "postgresql+asyncpg://u:p@localhost:5432/db",
    "redis_url": "redis://localhost:6379/0",
}
SAFE_SECRET = "a-real-production-secret-value-at-least-32-bytes"
JWKS = "https://example.supabase.co/auth/v1/.well-known/jwks.json"


def _settings(**overrides: object) -> Settings:
    return Settings(**{**BASE, **overrides})  # type: ignore[arg-type]


def test_production_without_jwks_is_refused() -> None:
    """The core hole: prod + no Supabase = silent dev-auth fallback."""
    with pytest.raises(ValidationError, match="SUPABASE_JWKS_URL is empty"):
        _settings(environment="production", supabase_jwks_url="", dev_jwt_secret=SAFE_SECRET)


def test_production_with_default_dev_secret_is_refused() -> None:
    """JWKS set but the public default secret left in place is still unsafe."""
    with pytest.raises(ValidationError, match="DEV_JWT_SECRET is still the public default"):
        _settings(
            environment="production",
            supabase_jwks_url=JWKS,
            dev_jwt_secret=DEV_JWT_SECRET_DEFAULT,
        )


def test_production_with_debug_is_refused() -> None:
    with pytest.raises(ValidationError, match="DEBUG is true"):
        _settings(
            environment="production",
            supabase_jwks_url=JWKS,
            dev_jwt_secret=SAFE_SECRET,
            debug=True,
        )


def test_production_properly_configured_boots() -> None:
    s = _settings(
        environment="production",
        supabase_jwks_url=JWKS,
        dev_jwt_secret=SAFE_SECRET,
        debug=False,
    )
    assert s.environment == "production"


@pytest.mark.parametrize("env", ["local", "preview", "staging"])
def test_non_production_keeps_the_dev_fallback(env: str) -> None:
    """Local dev and CI must continue to work with no Supabase project."""
    s = _settings(environment=env, supabase_jwks_url="", dev_jwt_secret=DEV_JWT_SECRET_DEFAULT)
    assert s.environment == env
