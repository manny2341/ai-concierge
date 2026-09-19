"""auth — add users.password_hash + invites table

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-16
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")

    op.execute("""
        CREATE TABLE invites (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            email CITEXT NOT NULL,
            role VARCHAR(32) NOT NULL,
            invited_by UUID REFERENCES users(id) ON DELETE SET NULL,
            token VARCHAR(64) UNIQUE NOT NULL,
            accepted_at TIMESTAMPTZ,
            expires_at TIMESTAMPTZ NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_invites_tenant_id ON invites (tenant_id)")
    op.execute("CREATE INDEX ix_invites_email ON invites (email)")

    # RLS: invites are tenant-scoped.
    op.execute("ALTER TABLE invites ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE invites FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation ON invites
            USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
    """)

    # The invite-accept path is tricky under RLS: the invitee doesn't have a tenant
    # context yet, so they can't SELECT the invite by token. We grant a bespoke
    # SELECT policy for anyone holding the token — the token itself is the capability.
    op.execute("""
        CREATE POLICY accept_by_token ON invites
            FOR SELECT
            USING (
                current_setting('app.accepting_invite_token', true) IS NOT NULL
                AND token = current_setting('app.accepting_invite_token', true)
            )
    """)

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON invites TO concierge_app")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS invites CASCADE")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS password_hash")
