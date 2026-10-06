"""llm_usage — per-tenant LLM token accounting for the spend cap

The risk register names LLM cost overrun as the top risk and assumes a
per-tenant token cap, a kill switch and an alert at 80%. None of it existed.

Accounting is a monthly rollup per (tenant, model) rather than one row per
request: the cap only needs a running total, and a row per request would grow
without bound for no benefit. ``request_count`` is kept so average cost per
conversation can still be derived.

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE llm_usage (
            id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id     UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            period_start  DATE NOT NULL,
            model         TEXT NOT NULL,
            input_tokens  BIGINT NOT NULL DEFAULT 0,
            output_tokens BIGINT NOT NULL DEFAULT 0,
            request_count BIGINT NOT NULL DEFAULT 0,
            created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT llm_usage_tokens_non_negative
                CHECK (input_tokens >= 0 AND output_tokens >= 0 AND request_count >= 0)
        )
    """)

    # The upsert target. One row per tenant per month per model.
    op.execute("""
        CREATE UNIQUE INDEX llm_usage_tenant_period_model_key
            ON llm_usage (tenant_id, period_start, model)
    """)
    # Reading the running total for a tenant's current period is the hot path.
    op.execute("CREATE INDEX llm_usage_tenant_period_idx ON llm_usage (tenant_id, period_start)")

    # Per-tenant cap override. NULL means "use the global default".
    op.execute("ALTER TABLE tenants ADD COLUMN llm_monthly_token_cap BIGINT")
    # Per-tenant kill switch, independent of the global one.
    op.execute("ALTER TABLE tenants ADD COLUMN llm_enabled BOOLEAN NOT NULL DEFAULT TRUE")

    op.execute("ALTER TABLE llm_usage ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE llm_usage FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation ON llm_usage
            USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
    """)

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON llm_usage TO concierge_app")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS llm_usage")
    op.execute("ALTER TABLE tenants DROP COLUMN IF EXISTS llm_enabled")
    op.execute("ALTER TABLE tenants DROP COLUMN IF EXISTS llm_monthly_token_cap")
