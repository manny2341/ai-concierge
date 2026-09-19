"""tenants — per-tenant wrapped DEK for PII envelope encryption

Revision ID: 0004
Revises: 0003
Create Date: 2026-07-18
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE tenants ADD COLUMN dek_wrapped BYTEA")
    op.execute("ALTER TABLE tenants ADD COLUMN dek_created_at TIMESTAMPTZ")


def downgrade() -> None:
    op.execute("ALTER TABLE tenants DROP COLUMN IF EXISTS dek_created_at")
    op.execute("ALTER TABLE tenants DROP COLUMN IF EXISTS dek_wrapped")
