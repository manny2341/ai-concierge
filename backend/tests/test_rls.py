"""Row-Level Security integration tests.

Phase 3 acceptance gate: tenant A inserts a room; tenant B queries and sees zero rows.
"""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def _mk_tenant(db: AsyncSession, slug: str) -> str:
    """Insert a tenant (RLS-free table). Return id as string."""
    tid = str(uuid4())
    await db.execute(
        text(
            "INSERT INTO tenants (id, slug, name) "
            "VALUES (:id, :slug, :name)"
        ),
        {"id": tid, "slug": slug, "name": slug.replace("-", " ").title()},
    )
    return tid


async def _mk_property(db: AsyncSession, tenant_id: str, name: str) -> str:
    pid = str(uuid4())
    await db.execute(
        text(
            "INSERT INTO properties (id, tenant_id, name, type) "
            "VALUES (:id, :tid, :name, 'student')"
        ),
        {"id": pid, "tid": tenant_id, "name": name},
    )
    return pid


async def _mk_room(db: AsyncSession, tenant_id: str, property_id: str, name: str) -> str:
    rid = str(uuid4())
    await db.execute(
        text(
            "INSERT INTO rooms (id, tenant_id, property_id, name, room_type, "
            "price_amount, price_period) "
            "VALUES (:id, :tid, :pid, :name, 'studio', 199, 'week')"
        ),
        {"id": rid, "tid": tenant_id, "pid": property_id, "name": name},
    )
    return rid


async def _set_tenant(db: AsyncSession, tenant_id: str) -> None:
    await db.execute(text(f"SET LOCAL app.current_tenant_id = '{tenant_id}'"))


@pytest.mark.asyncio
async def test_tenant_cannot_read_other_tenant_rooms(db: AsyncSession) -> None:
    """The core RLS guarantee: tenant B cannot see tenant A's rooms."""
    tenant_a = await _mk_tenant(db, f"tenant-a-{uuid4().hex[:6]}")
    tenant_b = await _mk_tenant(db, f"tenant-b-{uuid4().hex[:6]}")

    # Tenant A creates a property + room.
    await _set_tenant(db, tenant_a)
    prop_a = await _mk_property(db, tenant_a, "Alpha House")
    await _mk_room(db, tenant_a, prop_a, "Room A1")

    # Sanity: as tenant A, count is 1.
    count_a = (await db.execute(text("SELECT COUNT(*) FROM rooms"))).scalar_one()
    assert count_a == 1, "tenant A should see its own room"

    # Switch context: as tenant B, count must be 0.
    await _set_tenant(db, tenant_b)
    count_b = (await db.execute(text("SELECT COUNT(*) FROM rooms"))).scalar_one()
    assert count_b == 0, "tenant B must not see tenant A's rooms"


@pytest.mark.asyncio
async def test_no_tenant_context_returns_no_rows(db: AsyncSession) -> None:
    """Without setting app.current_tenant_id, nothing is visible."""
    tenant = await _mk_tenant(db, f"tenant-c-{uuid4().hex[:6]}")
    await _set_tenant(db, tenant)
    prop = await _mk_property(db, tenant, "Gamma House")
    await _mk_room(db, tenant, prop, "Room G1")

    # New transaction (in the same session, via RESET) — actually SET LOCAL
    # is scoped to this txn, so we simulate "no context" by resetting.
    await db.execute(text("RESET app.current_tenant_id"))
    count = (await db.execute(text("SELECT COUNT(*) FROM rooms"))).scalar_one()
    assert count == 0, "no tenant context ⇒ no rows"


@pytest.mark.asyncio
async def test_cross_tenant_insert_blocked_by_with_check(db: AsyncSession) -> None:
    """Setting tenant A but inserting with tenant B's id should fail the WITH CHECK policy."""
    tenant_a = await _mk_tenant(db, f"tenant-d-{uuid4().hex[:6]}")
    tenant_b = await _mk_tenant(db, f"tenant-e-{uuid4().hex[:6]}")

    await _set_tenant(db, tenant_a)
    prop_a = await _mk_property(db, tenant_a, "Delta House")

    # Try to insert a room claiming tenant B while our session is tenant A.
    with pytest.raises(Exception) as exc_info:  # noqa: PT011
        await db.execute(
            text(
                "INSERT INTO rooms (id, tenant_id, property_id, name, room_type, "
                "price_amount, price_period) "
                "VALUES (:id, :bad_tid, :pid, 'sneaky', 'studio', 199, 'week')"
            ),
            {"id": str(uuid4()), "bad_tid": tenant_b, "pid": prop_a},
        )
    # Postgres raises "new row violates row-level security policy"
    assert "row-level security" in str(exc_info.value).lower() or "policy" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_global_facilities_visible_to_all_tenants(db: AsyncSession) -> None:
    """Facilities with tenant_id IS NULL are the global catalog — visible to any tenant."""
    tenant = await _mk_tenant(db, f"tenant-f-{uuid4().hex[:6]}")

    # Insert a global facility (no tenant context — WITH CHECK allows NULL tenant_id).
    global_key = f"test_{uuid4().hex[:6]}"
    await db.execute(
        text(
            "INSERT INTO facilities (tenant_id, key, label) "
            "VALUES (NULL, :k, 'Test Facility')"
        ),
        {"k": global_key},
    )

    await _set_tenant(db, tenant)
    row = (
        await db.execute(
            text("SELECT COUNT(*) FROM facilities WHERE key = :k"),
            {"k": global_key},
        )
    ).scalar_one()
    assert row == 1, "global facility should be visible to any tenant"
