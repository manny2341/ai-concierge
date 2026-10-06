"""tenants — per-tenant wrapped DEK for PII envelope encryption

Revision ID: 0004
Revises: 0003
Create Date: 2026-07-18
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE tenants ADD COLUMN dek_wrapped BYTEA")
    op.execute("ALTER TABLE tenants ADD COLUMN dek_created_at TIMESTAMPTZ")


def downgrade() -> None:
    op.execute("ALTER TABLE tenants DROP COLUMN IF EXISTS dek_created_at")
    op.execute("ALTER TABLE tenants DROP COLUMN IF EXISTS dek_wrapped")
