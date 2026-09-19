from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, RedisDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    environment: Literal["local", "preview", "staging", "production"] = "local"
    debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["json", "console"] = "console"

    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    # Public base URL for the backend — used to build image URLs. In dev this is
    # localhost:8080; in prod it's the deployed backend host.
    public_api_base: str = "http://localhost:8080"

    database_url: PostgresDsn  # Regular app connection (RLS applies)
    database_admin_url: PostgresDsn | None = None  # Superuser: migrations, extensions
    database_pool_size: int = 10
    database_max_overflow: int = 5

    redis_url: RedisDsn

    llm_provider: Literal["anthropic", "openai"] = "anthropic"
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    chat_model: str = "claude-sonnet-4-6"
    classifier_model: str = "claude-haiku-4-5-20251001"
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536

    # Auth. When SUPABASE_JWKS_URL is set, JWTs are verified against Supabase's JWKS.
    # Otherwise the backend runs in "dev mode": auth endpoints issue tokens signed
    # with DEV_JWT_SECRET and verifies them with the same secret. Dev mode is a
    # local-only fallback so we don't need to provision Supabase before Phase 4.
    supabase_jwks_url: str = ""
    supabase_jwt_audience: str = "authenticated"
    dev_jwt_secret: str = "dev-only-secret-please-change-me-32-bytes-min"
    dev_jwt_ttl_minutes: int = 60 * 24  # 24h in dev

    r2_endpoint: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket: str = "ai-concierge-dev"

    sentry_dsn: str = ""

    # Email
    resend_api_key: str = ""
    email_from: str = "AI Concierge <concierge@example.com>"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
