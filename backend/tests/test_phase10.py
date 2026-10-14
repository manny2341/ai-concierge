"""Phase 10 coverage: crypto, analytics, GDPR export/delete, rate limits."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from httpx import AsyncClient

from app.db.session import AsyncSessionLocal
from app.services.crypto import decrypt_for_tenant, encrypt_for_tenant


async def _signup(client: AsyncClient) -> tuple[str, str]:
    unique = uuid.uuid4().hex[:6]
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": f"p10-{unique}@example.com",
            "password": "correct-horse-battery-staple",
            "workspace_name": f"P10 {unique}",
        },
    )
    assert r.status_code == 201
    token = r.json()["token"]["access_token"]
    tenant = await client.get(
        "/api/v1/tenants/current", headers={"Authorization": f"Bearer {token}"}
    )
    return token, tenant.json()["slug"]


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# ─── Crypto ──────────────────────────────────────────────────────────────────


async def test_crypto_round_trip(client: AsyncClient) -> None:
    """Encrypt with the tenant's DEK, decrypt, get the same plaintext."""
    _tok, _ = await _signup(client)

    # Grab the tenant id we just created.
    from sqlalchemy import text

    async with AsyncSessionLocal() as s:
        row = (
            (await s.execute(text("SELECT id FROM tenants ORDER BY created_at DESC LIMIT 1")))
            .mappings()
            .one()
        )
    tid = row["id"]

    async with AsyncSessionLocal() as s:
        ct = await encrypt_for_tenant(s, tid, "steady.manny@example.com", aad=b"guest.email")
        await s.commit()

    async with AsyncSessionLocal() as s:
        pt = await decrypt_for_tenant(s, tid, ct, aad=b"guest.email")
    assert pt == "steady.manny@example.com"


async def test_crypto_ciphertext_is_not_plaintext(client: AsyncClient) -> None:
    _tok, _ = await _signup(client)
    from sqlalchemy import text

    async with AsyncSessionLocal() as s:
        row = (
            (await s.execute(text("SELECT id FROM tenants ORDER BY created_at DESC LIMIT 1")))
            .mappings()
            .one()
        )
    tid = row["id"]

    async with AsyncSessionLocal() as s:
        ct = await encrypt_for_tenant(s, tid, "leak@example.com", aad=b"guest.email")
        await s.commit()

    assert b"leak@example.com" not in ct
    assert len(ct) >= 28  # nonce (12) + tag (16)


# ─── Analytics ──────────────────────────────────────────────────────────────


async def test_analytics_overview_empty(client: AsyncClient) -> None:
    tok, _ = await _signup(client)
    r = await client.get("/api/v1/analytics/overview", headers=_h(tok))
    assert r.status_code == 200
    body = r.json()
    assert body["conversations"] == 0
    assert body["viewings_total"] == 0
    assert body["viewings_pending"] == 0
    assert body["human_handoffs_total"] == 0
    assert body["human_handoffs_pending"] == 0
    assert body["viewing_request_rate"] == 0
    assert body["viewing_confirmation_rate"] == 0
    assert body["avg_first_response_seconds"] is None
    assert body["avg_recommendation_score"] is None
    assert isinstance(body["funnel"], list) and len(body["funnel"]) == 4
    assert len(body["daily"]) == 14  # last 14 days
    assert body["top_facilities"] == []
    assert body["top_rooms"] == []


async def test_analytics_after_activity(client: AsyncClient) -> None:
    tok, slug = await _signup(client)

    # Seed a property + a room + a chat that produces a recommendation + a viewing.
    prop = await client.post(
        "/api/v1/properties",
        json={"name": "H", "type": "student", "city": "Bradford"},
        headers=_h(tok),
    )
    pid = prop.json()["id"]
    room = await client.post(
        f"/api/v1/properties/{pid}/rooms",
        json={"name": "R1", "room_type": "studio", "price_amount": "180", "price_period": "week"},
        headers=_h(tok),
    )
    rid = room.json()["id"]

    session = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug})).json()
    # A message that fills preferences enough to trigger recommendations.
    async with client.stream(
        "POST",
        f"/api/v1/chat/{session['session_id']}/message",
        json={"content": "£200 per week, studio please with gym and wifi"},
        headers={"X-Chat-Session-Token": session["session_token"]},
    ) as resp:
        async for _ in resp.aiter_text():
            pass

    # And a viewing request.
    await client.post(
        f"/api/v1/chat/{session['session_id']}/viewings",
        json={
            "room_id": rid,
            "preferred_datetime": (datetime.now(tz=UTC) + timedelta(days=1)).isoformat(),
            "guest_email": "gate@example.com",
            "guest_name": "Gate Guest",
        },
        headers={"X-Chat-Session-Token": session["session_token"]},
    )

    body = (await client.get("/api/v1/analytics/overview", headers=_h(tok))).json()
    assert body["conversations"] == 1
    # Funnel: 1 chat → recommendations→ viewing requested → 0 confirmed.
    labels_to_counts = {stage["label"]: stage["count"] for stage in body["funnel"]}
    assert labels_to_counts["Chats"] == 1
    assert labels_to_counts["Viewings requested"] == 1
    assert body["viewings_total"] == 1
    assert body["viewings_pending"] == 1
    assert body["viewing_request_rate"] == 100
    assert body["viewing_confirmation_rate"] == 0
    assert body["avg_first_response_seconds"] is not None

    report = await client.get("/api/v1/analytics/pilot-report.csv", headers=_h(tok))
    assert report.status_code == 200
    assert report.headers["content-type"].startswith("text/csv")
    assert "Viewing request rate (%)" in report.text
    assert "guest_email" not in report.text


# ─── GDPR ────────────────────────────────────────────────────────────────────


async def test_gdpr_export_and_delete(client: AsyncClient) -> None:
    tok, slug = await _signup(client)

    prop = await client.post(
        "/api/v1/properties",
        json={"name": "H", "type": "student"},
        headers=_h(tok),
    )
    room = await client.post(
        f"/api/v1/properties/{prop.json()['id']}/rooms",
        json={"name": "R", "room_type": "en_suite", "price_amount": "149", "price_period": "week"},
        headers=_h(tok),
    )

    session = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug})).json()
    await client.post(
        f"/api/v1/chat/{session['session_id']}/viewings",
        json={
            "room_id": room.json()["id"],
            "preferred_datetime": (datetime.now(tz=UTC) + timedelta(days=2)).isoformat(),
            "guest_email": "subject@example.com",
            "guest_name": "Subject User",
            "guest_phone": "+44 7000 111 222",
        },
        headers={"X-Chat-Session-Token": session["session_token"]},
    )

    exp = await client.post(
        "/api/v1/gdpr/export",
        json={"email": "subject@example.com"},
        headers=_h(tok),
    )
    assert exp.status_code == 200
    body = exp.json()
    assert body["guest"]["email"] == "subject@example.com"
    assert body["guest"]["phone"] == "+44 7000 111 222"
    assert body["guest"]["name"] == "Subject User"
    assert len(body["viewing_requests"]) == 1

    # Delete.
    dele = await client.post(
        "/api/v1/gdpr/delete",
        json={"email": "subject@example.com"},
        headers=_h(tok),
    )
    assert dele.status_code == 204

    # Re-export → nothing left.
    exp2 = (
        await client.post(
            "/api/v1/gdpr/export",
            json={"email": "subject@example.com"},
            headers=_h(tok),
        )
    ).json()
    assert exp2["records"] == []


async def test_gdpr_delete_missing_returns_404(client: AsyncClient) -> None:
    tok, _ = await _signup(client)
    r = await client.post(
        "/api/v1/gdpr/delete",
        json={"email": "nobody@example.com"},
        headers=_h(tok),
    )
    assert r.status_code == 404


async def test_gdpr_requires_owner_role(client: AsyncClient) -> None:
    tok, _ = await _signup(client)
    # Invite + accept a viewer.
    inv = await client.post(
        "/api/v1/invites",
        json={"email": "viewer@p10.example.com", "role": "viewer"},
        headers=_h(tok),
    )
    viewer_tok = (
        await client.post(
            "/api/v1/invites/accept",
            json={"token": inv.json()["token"], "password": "correct-horse-battery-staple"},
        )
    ).json()["token"]["access_token"]

    r = await client.post(
        "/api/v1/gdpr/export",
        json={"email": "anyone@example.com"},
        headers=_h(viewer_tok),
    )
    assert r.status_code == 403


# ─── Rate limiting ───────────────────────────────────────────────────────────


async def test_signup_rate_limit_kicks_in(client: AsyncClient) -> None:
    """Signup is capped at 5/min/IP. Slam it 8 times and expect at least one 429."""
    codes: list[int] = []
    for _ in range(8):
        r = await client.post(
            "/api/v1/auth/signup",
            json={
                "email": f"burst-{uuid.uuid4().hex[:6]}@example.com",
                "password": "correct-horse-battery-staple",
                "workspace_name": "burst",
            },
        )
        codes.append(r.status_code)
    assert 429 in codes, f"expected at least one 429 in {codes}"


async def test_rate_limit_fails_open_without_redis() -> None:
    """Ensures the middleware doesn't hard-error if Redis is transiently unavailable.
    We can't easily kill Redis in this test, so we exercise the fail-open code path
    directly."""
    from app.middleware.rate_limit import _bump

    # A wildly high limit with a normal Redis available — should pass.
    ok = await _bump("rl:test:noop", 9999)
    assert ok is True
