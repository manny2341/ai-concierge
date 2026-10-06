"""Test fixtures.

Strategy: at session start, create a dedicated `concierge_test` database and run
migrations. Individual tests get an `AsyncSession` bound to that DB. RLS tests
set `app.current_tenant_id` themselves.

The session-level setup is intentionally sync (psycopg + Alembic sync engine) to
avoid pytest-asyncio's event-loop-per-test scoping mess.
"""

import os
from collections.abc import AsyncIterator, Iterator

# CRITICAL: rewrite DATABASE_URL to the test DB BEFORE any `app.*` import.
# `app.db.session` creates its engine at import time and caches it; without
# this pre-load override, the app would connect to the dev DB and tests would
# pollute real data.
TEST_DB_NAME = "concierge_test"
_orig_db_url = os.environ.get("DATABASE_URL", "")
if _orig_db_url and "/concierge_test" not in _orig_db_url:
    os.environ["DATABASE_URL"] = _orig_db_url.rsplit("/", 1)[0] + f"/{TEST_DB_NAME}"

import psycopg  # noqa: E402
import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from alembic import command  # noqa: E402
from app.config import get_settings  # noqa: E402


def _split_url(url: str) -> tuple[str, str]:
    """Return (prefix_up_to_db_name, current_db_name)."""
    prefix, db = url.rsplit("/", 1)
    return prefix, db


def _admin_base_url() -> str:
    """Superuser URL used to CREATE/DROP the test DB and to run migrations."""
    return str(get_settings().database_admin_url or get_settings().database_url)


def _admin_url_sync() -> str:
    """Sync psycopg URL pointing at the default 'postgres' DB (for CREATE DATABASE)."""
    prefix, _ = _split_url(_admin_base_url())
    return f"{prefix}/postgres"


def _test_url_admin() -> str:
    """SQLAlchemy URL for Alembic to migrate the test DB — uses the admin role."""
    url = _admin_base_url().replace("postgresql://", "postgresql+psycopg://")
    prefix, _ = _split_url(url)
    return f"{prefix}/{TEST_DB_NAME}"


def _test_url_app() -> str:
    """SQLAlchemy URL for test sessions — uses the app role (RLS applies)."""
    url = str(get_settings().database_url).replace("postgresql://", "postgresql+psycopg://")
    prefix, _ = _split_url(url)
    return f"{prefix}/{TEST_DB_NAME}"


@pytest.fixture(scope="session", autouse=True)
def setup_test_database() -> Iterator[None]:
    """Create test DB and run migrations once per test session."""
    admin_url = _admin_url_sync()
    with psycopg.connect(admin_url, autocommit=True) as conn:
        conn.execute(
            f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            f"WHERE datname = '{TEST_DB_NAME}' AND pid <> pg_backend_pid()"
        )
        conn.execute(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}"')
        conn.execute(f'CREATE DATABASE "{TEST_DB_NAME}"')

    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", _test_url_admin())
    command.upgrade(cfg, "head")

    # Seed a minimal global facility catalog so property/room tests can pick
    # facility ids without depending on the demo seed script.
    with psycopg.connect(
        _admin_base_url().rsplit("/", 1)[0] + f"/{TEST_DB_NAME}", autocommit=True
    ) as conn:
        conn.execute(
            "INSERT INTO facilities (tenant_id, key, label, category) VALUES "
            "(NULL, 'wifi', 'Wi-Fi', 'basics'),"
            "(NULL, 'en_suite', 'En-suite bathroom', 'basics'),"
            "(NULL, 'study_desk', 'Study desk', 'study'),"
            "(NULL, 'gym', 'Gym', 'wellness'),"
            "(NULL, 'kitchen_shared', 'Shared kitchen', 'social'),"
            "(NULL, 'silent_floor', 'Silent floor', 'study')"
        )

    yield
    # Test DB is left in place for post-run inspection.


@pytest.fixture(autouse=True)
def _reset_rate_limit_counters() -> Iterator[None]:
    """Flush rate-limit keys so a burst test doesn't carry into the next."""
    import redis  # sync client is fine for setup/teardown

    from app.config import get_settings

    client = redis.from_url(str(get_settings().redis_url))
    try:
        for k in client.scan_iter("rl:*"):
            client.delete(k)
    except Exception:
        pass
    yield
    try:
        for k in client.scan_iter("rl:*"):
            client.delete(k)
        client.close()
    except Exception:
        pass


@pytest.fixture(autouse=True)
def _truncate_between_tests() -> Iterator[None]:
    """Wipe business tables between tests so state can't leak.

    Runs sync via psycopg with the admin (superuser) role so it can bypass RLS.
    We keep global facilities (tenant_id IS NULL) around since they're
    session-seeded and shared across tests.
    """
    yield
    with psycopg.connect(
        _admin_base_url().rsplit("/", 1)[0] + f"/{TEST_DB_NAME}",
        autocommit=True,
    ) as conn:
        # tenants CASCADE covers properties, rooms, room_facilities, invites,
        # documents, document_chunks, viewing_requests, audit_log and
        # tenant_scoring_config. users CASCADE covers users_tenants.
        #
        # guests must be named explicitly: it has no foreign key to tenants, so
        # CASCADE never reached it, and conversations -> guests means every
        # conversation, message and recommendation survived the wipe too. Rows
        # then accumulated across tests and leaked into count assertions.
        conn.execute("TRUNCATE tenants, users, guests RESTART IDENTITY CASCADE")
        # Drop any tenant-scoped facility rows, keep the global catalog.
        conn.execute("DELETE FROM facilities WHERE tenant_id IS NOT NULL")


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    """Fresh AsyncSession on the test DB, using the RLS-scoped app role."""
    engine = create_async_engine(_test_url_app())
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        try:
            yield session
        finally:
            await session.rollback()
    await engine.dispose()


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """HTTP client that talks to the FastAPI app in-process."""
    # DATABASE_URL was already pointed at concierge_test at module load.
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
