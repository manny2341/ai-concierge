"""chat — token-scoped SELECT policy on conversations

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-16

The public chat endpoint receives an opaque session_token and needs to find the
matching conversation row before it knows which tenant it belongs to (so it
can't set app.current_tenant_id yet). This bespoke SELECT policy lets any
caller read exactly the conversation whose token they present, mirroring the
invite-token pattern from migration 0002.
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE POLICY session_token_lookup ON conversations
            FOR SELECT
            USING (
                current_setting('app.chat_session_token', true) IS NOT NULL
                AND session_token = current_setting('app.chat_session_token', true)
            )
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS session_token_lookup ON conversations")
