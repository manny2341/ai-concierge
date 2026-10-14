from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, RedisDsn, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Sentinel default for DEV_JWT_SECRET. Deploying with this value in production is
# refused by _reject_insecure_production below — it is public in the source tree,
# so any token signed with it could be forged by anyone.
DEV_JWT_SECRET_DEFAULT = "dev-only-secret-please-change-me-32-bytes-min"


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

    # ─── Data retention ──────────────────────────────────────────────────────
    # Hard-delete conversations and their messages after this many days.
    # database-design.md section 7. 0 disables purging globally.
    # tenants.conversation_retention_days overrides this per tenant.
    retention_days_default: int = 90
    # audit_log is kept far longer: it is the record of who changed what, and is
    # what an incident investigation reads.
    audit_retention_days: int = 730
    # Safety rail: a single purge run will not delete more than this many
    # conversations. A misconfigured window should show up as a warning in the
    # logs, not as a silent mass deletion.
    retention_max_deletes_per_run: int = 5000

    # ─── LLM spend controls ──────────────────────────────────────────────────
    # Global kill switch. False stops every LLM call immediately, for all
    # tenants, without a redeploy of anything else.
    llm_enabled: bool = True
    # Monthly cap on input+output tokens per tenant. 0 means unlimited.
    # Tenants.llm_monthly_token_cap overrides this per tenant when set.
    llm_monthly_token_cap: int = 0
    # Fraction of the cap at which to start emitting warnings.
    llm_budget_warn_ratio: float = 0.8

    # Auth. When SUPABASE_JWKS_URL is set, JWTs are verified against Supabase's JWKS.
    # Otherwise the backend runs in "dev mode": auth endpoints issue tokens signed
    # with DEV_JWT_SECRET and verifies them with the same secret. Dev mode is a
    # local-only fallback so we don't need to provision Supabase before Phase 4.
    supabase_jwks_url: str = ""
    supabase_jwt_audience: str = "authenticated"
    dev_jwt_secret: str = DEV_JWT_SECRET_DEFAULT
    dev_jwt_ttl_minutes: int = 60 * 24  # 24h in dev

    # Local filesystem root for dev uploads. Absolute container path by default;
    # overridable so tests and native (non-container) runs don't need to write
    # to /app. Ignored once R2 credentials are configured.
    upload_root: str = "/app/uploads"

    r2_endpoint: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket: str = "ai-concierge-dev"
    # Optional legacy public address. New uploads stay private and are returned
    # through short-lived S3-compatible presigned GET URLs. Keeping this setting
    # lets deployments read rows written before the private-storage migration.
    r2_public_base: str = ""
    r2_signed_url_ttl_seconds: int = Field(default=900, ge=60, le=86_400)

    # Billing. Price ids point at recurring monthly Stripe Prices; product
    # amounts and tax behaviour remain managed in Stripe rather than code.
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_starter_price_id: str = ""
    stripe_growth_price_id: str = ""
    stripe_enterprise_price_id: str = ""
    frontend_url: str = "http://localhost:3000"

    sentry_dsn: str = ""

    # Email
    resend_api_key: str = ""
    email_from: str = "AI Concierge <concierge@example.com>"

    @model_validator(mode="after")
    def _reject_insecure_production(self) -> "Settings":
        """Refuse to boot a production instance that would fall back to dev auth.

        ``auth/jwt.py`` selects its verification mode from ``supabase_jwks_url``: when it
        is empty the backend verifies HS256 tokens with ``dev_jwt_secret`` instead. That
        fallback is correct locally and in CI, but in production it means anyone who can
        read this repository can mint a valid token for any tenant. Fail at import time
        rather than serve traffic in that state.
        """
        if self.environment != "production":
            return self

        problems: list[str] = []
        if not self.supabase_jwks_url:
            problems.append(
                "SUPABASE_JWKS_URL is empty — the backend would fall back to dev HS256 auth"
            )
        if self.dev_jwt_secret == DEV_JWT_SECRET_DEFAULT:
            problems.append("DEV_JWT_SECRET is still the public default value")
        if self.debug:
            problems.append("DEBUG is true")

        if problems:
            raise ValueError("refusing to start in production: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
