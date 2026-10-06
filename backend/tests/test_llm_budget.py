"""LLM spend controls: per-tenant token cap, kill switch, 80% alert.

The risk register lists LLM cost overrun as the top risk and assumes all three
exist. They did not until now, so these tests are the specification.

Note on the accounting numbers: MockLLM reports *estimated* tokens, so the
assertions here are about the control behaving correctly, not about the counts
being billable. Real numbers arrive from Anthropic's usage field.
"""

from __future__ import annotations

from datetime import date
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from app.config import get_settings
from app.db.session import AsyncSessionLocal
from app.services.llm.base import TokenUsage
from app.services.usage import (
    LLMBudgetExceededError,
    LLMDisabledError,
    assert_can_call_llm,
    load_budget,
    period_start,
    record_usage,
)


async def _signup(client: AsyncClient, email: str = "budget@example.com") -> tuple[str, UUID, str]:
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": "correct-horse-battery-staple",
            "full_name": "Budget Owner",
            "workspace_name": "Budget Co",
        },
    )
    assert r.status_code == 201, r.text
    token = r.json()["token"]["access_token"]
    tenant = (
        await client.get("/api/v1/tenants/current", headers={"Authorization": f"Bearer {token}"})
    ).json()
    return token, UUID(tenant["id"]), tenant["slug"]


async def _set_tenant_columns(tenant_id: UUID, **cols: object) -> None:
    """Write the per-tenant spend columns directly (no admin API for them yet)."""
    assigns = ", ".join(f"{k} = :{k}" for k in cols)
    async with AsyncSessionLocal() as s:
        await s.execute(
            text("SELECT set_config('app.current_tenant_id', :t, true)"),
            {"t": str(tenant_id)},
        )
        await s.execute(
            text(f"UPDATE tenants SET {assigns} WHERE id = :t"),
            {"t": str(tenant_id), **cols},
        )
        await s.commit()


async def _budget(tenant_id: UUID):
    async with AsyncSessionLocal() as s:
        await s.execute(
            text("SELECT set_config('app.current_tenant_id', :t, true)"),
            {"t": str(tenant_id)},
        )
        return await load_budget(s, tenant_id)


# ── accounting ───────────────────────────────────────────────────────────────


async def test_usage_accumulates_into_a_monthly_rollup(client: AsyncClient) -> None:
    _, tenant_id, _ = await _signup(client)

    await record_usage(tenant_id, TokenUsage(model="m", input_tokens=100, output_tokens=50))
    await record_usage(tenant_id, TokenUsage(model="m", input_tokens=10, output_tokens=5))

    b = await _budget(tenant_id)
    assert b.used == 165

    async with AsyncSessionLocal() as s:
        await s.execute(
            text("SELECT set_config('app.current_tenant_id', :t, true)"), {"t": str(tenant_id)}
        )
        row = (
            (
                await s.execute(
                    text(
                        "SELECT request_count, input_tokens, output_tokens FROM llm_usage "
                        "WHERE tenant_id = :t AND model = 'm'"
                    ),
                    {"t": str(tenant_id)},
                )
            )
            .mappings()
            .one()
        )
    # Two calls collapse into one row rather than growing the table per request.
    assert row["request_count"] == 2
    assert row["input_tokens"] == 110
    assert row["output_tokens"] == 55


async def test_models_are_accounted_separately_but_counted_together(client: AsyncClient) -> None:
    _, tenant_id, _ = await _signup(client)
    await record_usage(tenant_id, TokenUsage(model="sonnet", input_tokens=100, output_tokens=0))
    await record_usage(tenant_id, TokenUsage(model="haiku", input_tokens=20, output_tokens=0))

    async with AsyncSessionLocal() as s:
        await s.execute(
            text("SELECT set_config('app.current_tenant_id', :t, true)"), {"t": str(tenant_id)}
        )
        n = (
            await s.execute(
                text("SELECT count(*) FROM llm_usage WHERE tenant_id = :t"), {"t": str(tenant_id)}
            )
        ).scalar_one()
    assert n == 2
    assert (await _budget(tenant_id)).used == 120


async def test_zero_token_usage_is_not_recorded(client: AsyncClient) -> None:
    _, tenant_id, _ = await _signup(client)
    await record_usage(tenant_id, TokenUsage(model="m", input_tokens=0, output_tokens=0))
    assert (await _budget(tenant_id)).used == 0


async def test_usage_is_scoped_to_the_current_month(client: AsyncClient) -> None:
    _, tenant_id, _ = await _signup(client)
    await record_usage(tenant_id, TokenUsage(model="m", input_tokens=500, output_tokens=0))

    # A row attributed to a previous period must not count against this month.
    async with AsyncSessionLocal() as s:
        await s.execute(
            text("SELECT set_config('app.current_tenant_id', :t, true)"), {"t": str(tenant_id)}
        )
        await s.execute(
            text(
                "INSERT INTO llm_usage (tenant_id, period_start, model, input_tokens) "
                "VALUES (:t, :p, 'old', 9999)"
            ),
            {"t": str(tenant_id), "p": date(2000, 1, 1)},
        )
        await s.commit()

    assert (await _budget(tenant_id)).used == 500


def test_period_start_is_the_first_of_the_month() -> None:
    assert period_start(date(2026, 10, 6)) == date(2026, 10, 1)
    assert period_start(date(2026, 1, 31)) == date(2026, 1, 1)


# ── the cap ──────────────────────────────────────────────────────────────────


async def test_no_cap_configured_means_unlimited(client: AsyncClient) -> None:
    _, tenant_id, _ = await _signup(client)
    await record_usage(tenant_id, TokenUsage(model="m", input_tokens=10**9, output_tokens=0))
    b = await assert_can_call_llm(tenant_id)
    assert b.unlimited


async def test_per_tenant_cap_blocks_once_reached(client: AsyncClient) -> None:
    _, tenant_id, _ = await _signup(client)
    await _set_tenant_columns(tenant_id, llm_monthly_token_cap=1000)

    await record_usage(tenant_id, TokenUsage(model="m", input_tokens=999, output_tokens=0))
    await assert_can_call_llm(tenant_id)  # still under

    await record_usage(tenant_id, TokenUsage(model="m", input_tokens=1, output_tokens=0))
    with pytest.raises(LLMBudgetExceededError) as e:
        await assert_can_call_llm(tenant_id)
    assert e.value.used == 1000
    assert e.value.cap == 1000


async def test_tenant_cap_overrides_the_global_default(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, tenant_id, _ = await _signup(client)
    monkeypatch.setattr(get_settings(), "llm_monthly_token_cap", 10, raising=False)

    # The tenant's own, larger allowance wins over the tight global default.
    await _set_tenant_columns(tenant_id, llm_monthly_token_cap=100_000)
    await record_usage(tenant_id, TokenUsage(model="m", input_tokens=50, output_tokens=0))
    b = await assert_can_call_llm(tenant_id)
    assert b.cap == 100_000


async def test_global_cap_applies_when_tenant_has_no_override(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, tenant_id, _ = await _signup(client)
    monkeypatch.setattr(get_settings(), "llm_monthly_token_cap", 100, raising=False)

    await record_usage(tenant_id, TokenUsage(model="m", input_tokens=100, output_tokens=0))
    with pytest.raises(LLMBudgetExceededError):
        await assert_can_call_llm(tenant_id)


async def test_budget_is_per_tenant(client: AsyncClient) -> None:
    """One tenant exhausting its allowance must not affect another."""
    _, a_id, _ = await _signup(client, "a-budget@example.com")
    _, b_id, _ = await _signup(client, "b-budget@example.com")

    await _set_tenant_columns(a_id, llm_monthly_token_cap=100)
    await _set_tenant_columns(b_id, llm_monthly_token_cap=100)
    await record_usage(a_id, TokenUsage(model="m", input_tokens=100, output_tokens=0))

    with pytest.raises(LLMBudgetExceededError):
        await assert_can_call_llm(a_id)
    await assert_can_call_llm(b_id)
    assert (await _budget(b_id)).used == 0


# ── the kill switch ──────────────────────────────────────────────────────────


async def test_global_kill_switch_stops_everyone(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, tenant_id, _ = await _signup(client)
    monkeypatch.setattr(get_settings(), "llm_enabled", False, raising=False)
    with pytest.raises(LLMDisabledError):
        await assert_can_call_llm(tenant_id)


async def test_per_tenant_kill_switch(client: AsyncClient) -> None:
    _, a_id, _ = await _signup(client, "a-kill@example.com")
    _, b_id, _ = await _signup(client, "b-kill@example.com")

    await _set_tenant_columns(a_id, llm_enabled=False)
    with pytest.raises(LLMDisabledError):
        await assert_can_call_llm(a_id)
    await assert_can_call_llm(b_id)


async def test_unknown_tenant_fails_closed(client: AsyncClient) -> None:
    """A spend control must not default to unlimited when it cannot read the row."""
    with pytest.raises(LLMDisabledError):
        await assert_can_call_llm(UUID("00000000-0000-0000-0000-000000000000"))


# ── enforcement at the chat endpoint ─────────────────────────────────────────


async def _open_session(client: AsyncClient, slug: str) -> tuple[str, str]:
    s = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug})).json()
    return s["session_id"], s["session_token"]


async def _turn(client: AsyncClient, sid: str, stok: str, content: str):
    return await client.post(
        f"/api/v1/chat/{sid}/message",
        json={"content": content},
        headers={"X-Chat-Session-Token": stok},
    )


async def test_chat_turn_records_usage(client: AsyncClient) -> None:
    _, tenant_id, slug = await _signup(client)
    sid, stok = await _open_session(client, slug)

    assert (await _budget(tenant_id)).used == 0
    r = await _turn(client, sid, stok, "I need a studio near campus")
    assert r.status_code == 200, r.text

    # Both the classifier and the chat call must land in the ledger.
    assert (await _budget(tenant_id)).used > 0


async def test_chat_returns_429_once_the_cap_is_reached(client: AsyncClient) -> None:
    _, tenant_id, slug = await _signup(client)
    await _set_tenant_columns(tenant_id, llm_monthly_token_cap=10)
    await record_usage(tenant_id, TokenUsage(model="m", input_tokens=10, output_tokens=0))

    sid, stok = await _open_session(client, slug)
    r = await _turn(client, sid, stok, "Any rooms left?")

    assert r.status_code == 429, r.text
    assert "limit" in r.json()["detail"].lower()


async def test_chat_returns_503_when_the_kill_switch_is_on(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, _tenant_id, slug = await _signup(client)
    sid, stok = await _open_session(client, slug)

    monkeypatch.setattr(get_settings(), "llm_enabled", False, raising=False)
    r = await _turn(client, sid, stok, "Any rooms left?")
    assert r.status_code == 503, r.text


async def test_a_blocked_turn_persists_no_message_and_spends_nothing(
    client: AsyncClient,
) -> None:
    """Refusal must happen before any work: no message row, no further tokens."""
    _, tenant_id, slug = await _signup(client)
    await _set_tenant_columns(tenant_id, llm_monthly_token_cap=10)
    await record_usage(tenant_id, TokenUsage(model="m", input_tokens=10, output_tokens=0))
    before = (await _budget(tenant_id)).used

    sid, stok = await _open_session(client, slug)
    assert (await _turn(client, sid, stok, "hello?")).status_code == 429

    assert (await _budget(tenant_id)).used == before

    async with AsyncSessionLocal() as s:
        await s.execute(
            text("SELECT set_config('app.current_tenant_id', :t, true)"), {"t": str(tenant_id)}
        )
        n = (
            await s.execute(
                text("SELECT count(*) FROM messages WHERE conversation_id = :c"), {"c": sid}
            )
        ).scalar_one()
    assert n == 0, "a refused turn should not leave a message behind"


async def test_analytics_overview_exposes_usage_against_the_cap(client: AsyncClient) -> None:
    """An operator must be able to see the number the 80% alert refers to."""
    token, tenant_id, _ = await _signup(client)
    await _set_tenant_columns(tenant_id, llm_monthly_token_cap=5000)
    await record_usage(tenant_id, TokenUsage(model="m", input_tokens=400, output_tokens=100))

    body = (
        await client.get("/api/v1/analytics/overview", headers={"Authorization": f"Bearer {token}"})
    ).json()

    assert body["llm_usage"] == {"tokens_used": 500, "token_cap": 5000, "enabled": True}


async def test_analytics_reports_the_kill_switch(client: AsyncClient) -> None:
    token, tenant_id, _ = await _signup(client)
    await _set_tenant_columns(tenant_id, llm_enabled=False)

    body = (
        await client.get("/api/v1/analytics/overview", headers={"Authorization": f"Bearer {token}"})
    ).json()
    assert body["llm_usage"]["enabled"] is False
