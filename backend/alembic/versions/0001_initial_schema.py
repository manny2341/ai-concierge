"""initial schema — all 16 tables, extensions, indexes, RLS policies

Revision ID: 0001
Revises:
Create Date: 2026-07-16

Design source: docs/database-design.md
"""

import os
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Tenant-scoped tables (get RLS policies).
# Note: `facilities` allows NULL tenant_id for the global catalog — its policy is bespoke.
RLS_TABLES = [
    "properties",
    "rooms",
    "room_facilities",
    "documents",
    "document_chunks",
    "tenant_scoring_config",
    "guests",
    "conversations",
    "messages",
    "recommendations",
    "viewing_requests",
    "audit_log",
]


def upgrade() -> None:
    # ─── Extensions ──────────────────────────────────────────────────────────
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # ─── App-level role (RLS applies) ────────────────────────────────────────
    # The role that the app + seed script + tests connect as. It is NOT a
    # superuser, so RLS + FORCE ROW LEVEL SECURITY policies actually take effect.
    # `concierge` (POSTGRES_USER) remains the superuser used for migrations,
    # CREATE EXTENSION, and CREATE DATABASE operations.
    # Local development keeps the documented password, but a fresh hosted
    # database must receive DATABASE_APP_PASSWORD. Passing it through a
    # transaction-local PostgreSQL setting lets format(%L) quote it safely;
    # interpolating a secret into this migration would break on quotes and
    # create a SQL-injection footgun.
    app_password = os.environ.get("DATABASE_APP_PASSWORD", "concierge_dev")
    op.get_bind().execute(
        sa.text("SELECT set_config('app.concierge_app_password', :password, true)"),
        {"password": app_password},
    )
    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'concierge_app') THEN
                EXECUTE format(
                    'CREATE ROLE concierge_app LOGIN PASSWORD %L',
                    current_setting('app.concierge_app_password')
                );
            END IF;
        END $$;
    """)

    # ─── Tables ──────────────────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE tenants (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            slug CITEXT UNIQUE NOT NULL,
            name VARCHAR(255) NOT NULL,
            plan VARCHAR(32) NOT NULL DEFAULT 'trial',
            settings JSONB NOT NULL DEFAULT '{}',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            deleted_at TIMESTAMPTZ
        )
    """)
    op.execute("CREATE INDEX ix_tenants_deleted_at ON tenants (deleted_at)")

    op.execute("""
        CREATE TABLE users (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            email CITEXT UNIQUE NOT NULL,
            full_name VARCHAR(255),
            supabase_user_id UUID UNIQUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    op.execute("""
        CREATE TABLE users_tenants (
            user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            role VARCHAR(32) NOT NULL,
            invited_by UUID REFERENCES users(id) ON DELETE SET NULL,
            joined_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (user_id, tenant_id)
        )
    """)
    op.execute("CREATE INDEX ix_users_tenants_tenant_id ON users_tenants (tenant_id)")

    op.execute("""
        CREATE TABLE tenant_scoring_config (
            tenant_id UUID PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
            weights JSONB NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    op.execute("""
        CREATE TABLE properties (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            name VARCHAR(255) NOT NULL,
            type VARCHAR(32) NOT NULL,
            address_line1 VARCHAR(255),
            address_line2 VARCHAR(255),
            city VARCHAR(128),
            postcode VARCHAR(16),
            country VARCHAR(2) NOT NULL DEFAULT 'GB',
            latitude NUMERIC(9,6),
            longitude NUMERIC(9,6),
            description TEXT,
            hero_image_url TEXT,
            metadata JSONB NOT NULL DEFAULT '{}',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            deleted_at TIMESTAMPTZ
        )
    """)
    op.execute("CREATE INDEX ix_properties_tenant_id ON properties (tenant_id)")
    op.execute("CREATE INDEX ix_properties_tenant_city ON properties (tenant_id, city)")
    op.execute("CREATE INDEX ix_properties_metadata ON properties USING GIN (metadata)")
    op.execute("CREATE INDEX ix_properties_name_trgm ON properties USING GIN (name gin_trgm_ops)")
    op.execute("CREATE INDEX ix_properties_deleted_at ON properties (deleted_at)")

    op.execute("""
        CREATE TABLE rooms (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL,
            property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
            name VARCHAR(128) NOT NULL,
            room_type VARCHAR(32) NOT NULL,
            price_amount NUMERIC(10,2) NOT NULL,
            price_currency VARCHAR(3) NOT NULL DEFAULT 'GBP',
            price_period VARCHAR(16) NOT NULL,
            available_from DATE,
            available_until DATE,
            is_available BOOLEAN NOT NULL DEFAULT true,
            size_sqm NUMERIC(5,1),
            floor INTEGER,
            description TEXT,
            images TEXT[] NOT NULL DEFAULT '{}',
            metadata JSONB NOT NULL DEFAULT '{}',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            deleted_at TIMESTAMPTZ
        )
    """)
    op.execute("CREATE INDEX ix_rooms_tenant_id ON rooms (tenant_id)")
    op.execute("CREATE INDEX ix_rooms_property_id ON rooms (property_id)")
    op.execute(
        "CREATE INDEX ix_rooms_tenant_avail_price ON rooms (tenant_id, is_available, price_amount)"
    )
    op.execute("CREATE INDEX ix_rooms_metadata ON rooms USING GIN (metadata)")
    op.execute("CREATE INDEX ix_rooms_name_trgm ON rooms USING GIN (name gin_trgm_ops)")
    op.execute("CREATE INDEX ix_rooms_deleted_at ON rooms (deleted_at)")

    op.execute("""
        CREATE TABLE facilities (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID,
            key VARCHAR(64) NOT NULL,
            label VARCHAR(128) NOT NULL,
            category VARCHAR(32),
            icon VARCHAR(64),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_facilities_tenant_key UNIQUE NULLS NOT DISTINCT (tenant_id, key)
        )
    """)
    op.execute("CREATE INDEX ix_facilities_tenant_id ON facilities (tenant_id)")

    op.execute("""
        CREATE TABLE room_facilities (
            room_id UUID NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
            facility_id UUID NOT NULL REFERENCES facilities(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            PRIMARY KEY (room_id, facility_id)
        )
    """)
    op.execute("CREATE INDEX ix_room_facilities_tenant_id ON room_facilities (tenant_id)")

    op.execute("""
        CREATE TABLE documents (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL,
            property_id UUID REFERENCES properties(id) ON DELETE CASCADE,
            title VARCHAR(255) NOT NULL,
            source_url TEXT NOT NULL,
            mime_type VARCHAR(128) NOT NULL,
            byte_size BIGINT NOT NULL,
            status VARCHAR(32) NOT NULL DEFAULT 'pending',
            uploaded_by UUID REFERENCES users(id) ON DELETE SET NULL,
            metadata JSONB NOT NULL DEFAULT '{}',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            deleted_at TIMESTAMPTZ
        )
    """)
    op.execute("CREATE INDEX ix_documents_tenant_id ON documents (tenant_id)")
    op.execute("CREATE INDEX ix_documents_deleted_at ON documents (deleted_at)")

    op.execute("""
        CREATE TABLE document_chunks (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL,
            document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            token_count INTEGER NOT NULL,
            embedding vector(1536) NOT NULL,
            metadata JSONB NOT NULL DEFAULT '{}',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_document_chunks_tenant_id ON document_chunks (tenant_id)")
    op.execute("CREATE INDEX ix_document_chunks_document_id ON document_chunks (document_id)")
    op.execute(
        "CREATE INDEX ix_document_chunks_embedding "
        "ON document_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)"
    )

    op.execute("""
        CREATE TABLE guests (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL,
            email_encrypted BYTEA,
            email_hash BYTEA,
            phone_encrypted BYTEA,
            name VARCHAR(255),
            consent_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_guests_tenant_id ON guests (tenant_id)")
    op.execute("CREATE INDEX ix_guests_email_hash ON guests (email_hash)")

    op.execute("""
        CREATE TABLE conversations (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL,
            guest_id UUID REFERENCES guests(id) ON DELETE SET NULL,
            session_token VARCHAR(128) UNIQUE NOT NULL,
            channel VARCHAR(32) NOT NULL DEFAULT 'web',
            status VARCHAR(32) NOT NULL DEFAULT 'active',
            preferences JSONB NOT NULL DEFAULT '{}',
            summary TEXT,
            started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            ended_at TIMESTAMPTZ,
            metadata JSONB NOT NULL DEFAULT '{}'
        )
    """)
    op.execute(
        "CREATE INDEX ix_conversations_tenant_started ON conversations (tenant_id, started_at DESC)"
    )
    op.execute("CREATE INDEX ix_conversations_tenant_status ON conversations (tenant_id, status)")

    op.execute("""
        CREATE TABLE messages (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL,
            conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
            role VARCHAR(16) NOT NULL,
            content TEXT NOT NULL,
            tool_calls JSONB,
            tokens_in INTEGER,
            tokens_out INTEGER,
            model VARCHAR(64),
            retrieved_chunks UUID[],
            manager_feedback VARCHAR(32),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_messages_tenant_id ON messages (tenant_id)")
    op.execute(
        "CREATE INDEX ix_messages_conversation_created ON messages (conversation_id, created_at)"
    )

    op.execute("""
        CREATE TABLE recommendations (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL,
            conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
            room_id UUID NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
            score NUMERIC(5,2) NOT NULL,
            score_breakdown JSONB NOT NULL,
            reasoning TEXT,
            presented_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            clicked_at TIMESTAMPTZ
        )
    """)
    op.execute("CREATE INDEX ix_recommendations_tenant_id ON recommendations (tenant_id)")
    op.execute(
        "CREATE INDEX ix_recommendations_conversation_score ON recommendations (conversation_id, score DESC)"
    )
    op.execute(
        "CREATE INDEX ix_recommendations_tenant_room_presented ON recommendations (tenant_id, room_id, presented_at)"
    )

    op.execute("""
        CREATE TABLE viewing_requests (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL,
            conversation_id UUID REFERENCES conversations(id) ON DELETE SET NULL,
            room_id UUID NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
            guest_id UUID NOT NULL REFERENCES guests(id) ON DELETE CASCADE,
            preferred_datetime TIMESTAMPTZ NOT NULL,
            alternate_datetime TIMESTAMPTZ,
            status VARCHAR(32) NOT NULL DEFAULT 'pending',
            notes TEXT,
            confirmed_by UUID REFERENCES users(id) ON DELETE SET NULL,
            confirmed_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX ix_viewing_requests_inbox ON viewing_requests (tenant_id, status, preferred_datetime)"
    )

    op.execute("""
        CREATE TABLE audit_log (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL,
            actor_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
            action VARCHAR(64) NOT NULL,
            entity_type VARCHAR(64) NOT NULL,
            entity_id UUID,
            diff JSONB,
            ip_address INET,
            user_agent TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_audit_log_tenant_id ON audit_log (tenant_id)")
    op.execute("CREATE INDEX ix_audit_log_created_at ON audit_log (created_at)")

    # ─── Row-Level Security ──────────────────────────────────────────────────
    # Uniform tenant-isolation policy applied to every table with a plain tenant_id
    # column. FORCE ROW LEVEL SECURITY also applies the policy to the table owner
    # (which is what the app connects as), not just to non-owner roles.
    # `NULLIF(..., '')` guards against Postgres returning an empty string for an
    # unset custom GUC (behaviour differs from documented NULL in some paths).
    for table in RLS_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_isolation ON {table}
                USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
                WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
        """)

    # facilities allows NULL tenant_id (global catalog); rows are readable to anyone.
    op.execute("ALTER TABLE facilities ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE facilities FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation ON facilities
            USING (
                tenant_id IS NULL
                OR tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
            )
            WITH CHECK (
                tenant_id IS NULL
                OR tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
            )
    """)

    # ─── Grant privileges to concierge_app ───────────────────────────────────
    # Runtime role gets full DML on every table + sequence, but no schema/DDL rights.
    # Default privileges cover future tables created by later migrations.
    op.execute("GRANT USAGE ON SCHEMA public TO concierge_app")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO concierge_app"
    )
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO concierge_app")
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO concierge_app"
    )
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "GRANT USAGE, SELECT ON SEQUENCES TO concierge_app"
    )


def downgrade() -> None:
    for table in [
        "audit_log",
        "viewing_requests",
        "recommendations",
        "messages",
        "conversations",
        "guests",
        "document_chunks",
        "documents",
        "room_facilities",
        "facilities",
        "rooms",
        "properties",
        "tenant_scoring_config",
        "users_tenants",
        "users",
        "tenants",
    ]:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")

    op.execute("DROP EXTENSION IF EXISTS vector")
    op.execute('DROP EXTENSION IF EXISTS "uuid-ossp"')
    op.execute("DROP EXTENSION IF EXISTS pg_trgm")
    op.execute("DROP EXTENSION IF EXISTS citext")
