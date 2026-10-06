"""tenants — per-tenant data retention window

database-design.md section 7 specifies hard deletion of conversations and
messages after 90 days, configurable per tenant, and a two-year window on
audit_log. PRD open question 4 proposed the same. None of it was implemented:
transcripts containing guest PII accumulated indefinitely, which is a GDPR
storage-limitation problem as much as a disk one.

NULL means "use the global default" (RETENTION_DAYS_DEFAULT), matching how
llm_monthly_token_cap already works. 0 disables purging for that tenant, which
a tenant with a contractual archiving obligation may need.

Revision ID: 0006
Revises: 0005
Create Date: 2026-10-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE tenants ADD COLUMN conversation_retention_days INTEGER")
    # Purging selects by age across all tenants, so the scan wants an index on
    # the timestamp it filters.
    op.execute(
        "CREATE INDEX IF NOT EXISTS conversations_started_at_idx ON conversations (started_at)"
    )
    op.execute("CREATE INDEX IF NOT EXISTS audit_log_created_at_idx ON audit_log (created_at)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS audit_log_created_at_idx")
    op.execute("DROP INDEX IF EXISTS conversations_started_at_idx")
    op.execute("ALTER TABLE tenants DROP COLUMN IF EXISTS conversation_retention_days")
