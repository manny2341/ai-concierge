"""Stripe subscription state on tenants.

Revision ID: 0007
Revises: 0006
Create Date: 2026-10-14
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE tenants ADD COLUMN stripe_customer_id VARCHAR(255)")
    op.execute("ALTER TABLE tenants ADD COLUMN stripe_subscription_id VARCHAR(255)")
    op.execute(
        "ALTER TABLE tenants ADD COLUMN subscription_status VARCHAR(32) "
        "NOT NULL DEFAULT 'inactive'"
    )
    op.execute("ALTER TABLE tenants ADD COLUMN subscription_current_period_end TIMESTAMPTZ")
    op.execute(
        "CREATE UNIQUE INDEX tenants_stripe_customer_id_key "
        "ON tenants (stripe_customer_id) WHERE stripe_customer_id IS NOT NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX tenants_stripe_subscription_id_key "
        "ON tenants (stripe_subscription_id) WHERE stripe_subscription_id IS NOT NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS tenants_stripe_subscription_id_key")
    op.execute("DROP INDEX IF EXISTS tenants_stripe_customer_id_key")
    op.execute("ALTER TABLE tenants DROP COLUMN IF EXISTS subscription_current_period_end")
    op.execute("ALTER TABLE tenants DROP COLUMN IF EXISTS subscription_status")
    op.execute("ALTER TABLE tenants DROP COLUMN IF EXISTS stripe_subscription_id")
    op.execute("ALTER TABLE tenants DROP COLUMN IF EXISTS stripe_customer_id")
