"""property reconstruction job orchestration

Revision ID: 0008
Revises: 0007
Create Date: 2026-10-17
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE reconstruction_jobs (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL,
            property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
            requested_by UUID REFERENCES users(id) ON DELETE SET NULL,
            status VARCHAR(32) NOT NULL DEFAULT 'queued',
            provider VARCHAR(32) NOT NULL DEFAULT 'manual',
            provider_job_id VARCHAR(255),
            source_image_count INTEGER NOT NULL DEFAULT 0,
            source_manifest JSONB NOT NULL DEFAULT '{}',
            asset_url TEXT,
            preview_poster_url TEXT,
            error TEXT,
            metadata JSONB NOT NULL DEFAULT '{}',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_reconstruction_jobs_tenant_id ON reconstruction_jobs (tenant_id)")
    op.execute(
        "CREATE INDEX ix_reconstruction_jobs_property_id ON reconstruction_jobs (property_id)"
    )
    op.execute("CREATE INDEX ix_reconstruction_jobs_status ON reconstruction_jobs (status)")
    op.execute(
        "CREATE INDEX ix_reconstruction_jobs_property_created "
        "ON reconstruction_jobs (property_id, created_at DESC)"
    )
    op.execute("ALTER TABLE reconstruction_jobs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE reconstruction_jobs FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation ON reconstruction_jobs
            USING (
                tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
            )
            WITH CHECK (
                tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
            )
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON reconstruction_jobs TO concierge_app")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS reconstruction_jobs CASCADE")
