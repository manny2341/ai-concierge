"""Data retention purge.

database-design.md section 7 specified hard deletion of conversations after 90
days, configurable per tenant, and a two-year audit window. It was specified in
three documents and implemented in none, so transcripts holding the guest PII
that app/services/crypto.py exists to protect accumulated forever. Under GDPR
that is a storage-limitation failure.

Deletion must be hard: a soft flag would leave the PII in place and defeat the
purpose, so these tests assert rows are actually gone.
"""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from app.config import get_settings
from app.db.session import AsyncSessionLocal
from app.services.retention import purge


async def _signup(client: AsyncClient, email: str) -> tuple[str, UUID, str]:
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": "correct-horse-battery-staple",
            "full_name": "Retention Owner",
            "workspace_name": "Retention Co",
        },
    )
    assert r.status_code == 201, r.text
    token = r.json()["token"]["access_token"]
    t = (
        await client.get("/api/v1/tenants/current", headers={"Authorization": f"Bearer {token}"})
    ).json()
    return token, UUID(t["id"]), t["slug"]


async def _scoped(tenant_id: UUID):
    s = AsyncSessionLocal()
    await s.execute(
        text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
        {"setting_value": str(tenant_id)},
    )
    return s


async def _make_conversation(tenant_id: UUID, *, age_days: int) -> UUID:
    """Insert a conversation aged into the past, with one message."""
    conv_id = uuid4()
    async with await _scoped(tenant_id) as s:
        await s.execute(
            text(
                "INSERT INTO conversations"
                " (id, tenant_id, session_token, channel, status, started_at, preferences)"
                " VALUES (:id, :t, :tok, 'web', 'active',"
                " now() - make_interval(days => :age), '{}'::jsonb)"
            ),
            {
                "id": str(conv_id),
                "t": str(tenant_id),
                "tok": uuid4().hex,
                "age": age_days,
            },
        )
        await s.execute(
            text(
                "INSERT INTO messages (id, tenant_id, conversation_id, role, content)"
                " VALUES (:mid, :t, :cid, 'user', 'my phone number is 07700 900000')"
            ),
            {"mid": str(uuid4()), "t": str(tenant_id), "cid": str(conv_id)},
        )
        await s.commit()
    return conv_id


async def _counts(tenant_id: UUID, conv_id: UUID) -> tuple[int, int]:
    async with await _scoped(tenant_id) as s:
        c = (
            await s.execute(
                text("SELECT count(*) FROM conversations WHERE id = :c"), {"c": str(conv_id)}
            )
        ).scalar_one()
        m = (
            await s.execute(
                text("SELECT count(*) FROM messages WHERE conversation_id = :c"),
                {"c": str(conv_id)},
            )
        ).scalar_one()
    return int(c), int(m)


async def _set_window(tenant_id: UUID, days: int | None) -> None:
    async with await _scoped(tenant_id) as s:
        await s.execute(
            text("UPDATE tenants SET conversation_retention_days = :d WHERE id = :t"),
            {"d": days, "t": str(tenant_id)},
        )
        await s.commit()


# ── the default window ───────────────────────────────────────────────────────


async def test_conversation_past_the_default_window_is_hard_deleted(
    client: AsyncClient,
) -> None:
    _, tenant_id, _ = await _signup(client, "ret-a@example.com")
    conv = await _make_conversation(tenant_id, age_days=120)

    assert await _counts(tenant_id, conv) == (1, 1)
    await purge()
    # Both gone — messages cascade from conversations.
    assert await _counts(tenant_id, conv) == (0, 0)


async def test_recent_conversation_survives(client: AsyncClient) -> None:
    _, tenant_id, _ = await _signup(client, "ret-b@example.com")
    conv = await _make_conversation(tenant_id, age_days=10)
    await purge()
    assert await _counts(tenant_id, conv) == (1, 1)


async def test_a_conversation_just_inside_the_window_survives(client: AsyncClient) -> None:
    """Boundary: the window is 90 days, so 89 days old must be kept."""
    _, tenant_id, _ = await _signup(client, "ret-c@example.com")
    conv = await _make_conversation(tenant_id, age_days=89)
    await purge()
    assert await _counts(tenant_id, conv) == (1, 1)


# ── per-tenant override ──────────────────────────────────────────────────────


async def test_tenant_window_overrides_the_default(client: AsyncClient) -> None:
    _, tenant_id, _ = await _signup(client, "ret-d@example.com")
    await _set_window(tenant_id, 7)
    conv = await _make_conversation(tenant_id, age_days=30)

    await purge()
    assert await _counts(tenant_id, conv) == (0, 0)


async def test_zero_window_disables_purging_for_that_tenant(client: AsyncClient) -> None:
    """A tenant with a contractual archiving obligation must be able to opt out."""
    _, tenant_id, _ = await _signup(client, "ret-e@example.com")
    await _set_window(tenant_id, 0)
    conv = await _make_conversation(tenant_id, age_days=5000)

    await purge()
    assert await _counts(tenant_id, conv) == (1, 1)


async def test_purge_is_scoped_per_tenant(client: AsyncClient) -> None:
    """One tenant's short window must not reach another tenant's data."""
    _, a_id, _ = await _signup(client, "ret-f@example.com")
    _, b_id, _ = await _signup(client, "ret-g@example.com")

    await _set_window(a_id, 1)
    await _set_window(b_id, 0)
    a_conv = await _make_conversation(a_id, age_days=30)
    b_conv = await _make_conversation(b_id, age_days=30)

    await purge()
    assert await _counts(a_id, a_conv) == (0, 0)
    assert await _counts(b_id, b_conv) == (1, 1)


# ── dry run and safety rail ──────────────────────────────────────────────────


async def test_dry_run_reports_without_deleting(client: AsyncClient) -> None:
    _, tenant_id, _ = await _signup(client, "ret-h@example.com")
    conv = await _make_conversation(tenant_id, age_days=200)

    report = await purge(dry_run=True)
    assert report.conversations_deleted >= 1
    assert report.dry_run is True
    assert await _counts(tenant_id, conv) == (1, 1), "dry run must not delete"


async def test_a_run_is_capped_and_says_so(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A mistakenly short window must warn, not silently mass-delete."""
    _, tenant_id, _ = await _signup(client, "ret-i@example.com")
    monkeypatch.setattr(get_settings(), "retention_max_deletes_per_run", 2, raising=False)

    convs = [await _make_conversation(tenant_id, age_days=200) for _ in range(4)]

    report = await purge()
    assert report.conversations_deleted == 2
    assert str(tenant_id) in report.capped

    remaining = 0
    for c in convs:
        remaining += (await _counts(tenant_id, c))[0]
    assert remaining == 2, "the cap must leave the rest for the next run"


# ── audit log ────────────────────────────────────────────────────────────────


async def test_audit_rows_past_two_years_are_deleted(client: AsyncClient) -> None:
    _, tenant_id, _ = await _signup(client, "ret-j@example.com")

    async with await _scoped(tenant_id) as s:
        await s.execute(
            text(
                "INSERT INTO audit_log (id, tenant_id, action, entity_type, created_at)"
                " VALUES (:id, :t, 'room.create', 'room',"
                " now() - make_interval(days => 800))"
            ),
            {"id": str(uuid4()), "t": str(tenant_id)},
        )
        await s.commit()

    report = await purge()
    assert report.audit_rows_deleted >= 1


async def test_recent_audit_rows_survive(client: AsyncClient) -> None:
    """The audit log is the record of who changed what; it must outlive
    transcripts by a wide margin."""
    _, tenant_id, _ = await _signup(client, "ret-k@example.com")

    async with await _scoped(tenant_id) as s:
        await s.execute(
            text(
                "INSERT INTO audit_log (id, tenant_id, action, entity_type, created_at)"
                " VALUES (:id, :t, 'room.create', 'room', now() - make_interval(days => 120))"
            ),
            {"id": str(uuid4()), "t": str(tenant_id)},
        )
        await s.commit()

    await purge()

    # A fresh session: SET LOCAL is transaction-scoped, so reusing the one above
    # after its commit would lose the tenant context and RLS would report zero
    # rows whatever the data says.
    async with await _scoped(tenant_id) as s2:
        n = (
            await s2.execute(
                text("SELECT count(*) FROM audit_log WHERE tenant_id = :t"), {"t": str(tenant_id)}
            )
        ).scalar_one()
    assert int(n) >= 1
