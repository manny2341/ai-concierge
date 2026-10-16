"""Chat pipeline tests.

Covers the Phase 7 gate criteria:
  * public session creation
  * a multi-turn conversation extracts preferences correctly
  * transcript endpoints for the dashboard
  * cross-tenant isolation of transcripts
"""

from __future__ import annotations

import json
from typing import cast

from httpx import AsyncClient

from app.tasks.embed_document import _embed_document_async


async def _signup(client: AsyncClient, email: str, workspace: str) -> tuple[str, str]:
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": "correct-horse-battery-staple",
            "full_name": "Owner",
            "workspace_name": workspace,
        },
    )
    assert r.status_code == 201, r.text
    payload = r.json()
    token = payload["token"]["access_token"]
    tenant_r = await client.get(
        "/api/v1/tenants/current", headers={"Authorization": f"Bearer {token}"}
    )
    slug = tenant_r.json()["slug"]
    return token, slug


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _send(client: AsyncClient, session_id: str, session_token: str, content: str):
    """Post a user message and drain the SSE stream. Returns aggregated events."""
    async with client.stream(
        "POST",
        f"/api/v1/chat/{session_id}/message",
        json={"content": content},
        headers={"X-Chat-Session-Token": session_token},
    ) as resp:
        assert resp.status_code == 200, await resp.aread()
        buffer = ""
        events: list[dict] = []
        async for chunk in resp.aiter_text():
            buffer += chunk
            while "\n\n" in buffer:
                block, buffer = buffer.split("\n\n", 1)
                for line in block.split("\n"):
                    if line.startswith("data: "):
                        events.append(cast(dict, json.loads(line[6:])))
        return events


async def test_public_session_and_multi_turn(client: AsyncClient) -> None:
    owner_token, slug = await _signup(client, "chatgate@example.com", "Chat Co")

    # Guest opens a chat session.
    r = await client.post("/api/v1/chat/session", json={"tenant_slug": slug})
    assert r.status_code == 201, r.text
    payload = r.json()
    sid, stok, tenant_name = payload["session_id"], payload["session_token"], payload["tenant_name"]
    assert tenant_name == "Chat Co"

    # 8-turn conversation. Each turn accumulates more of the preference set.
    turns = [
        "Hi, I'm looking for a room",
        "My budget is around £900 per month",
        "I'd prefer a studio",
        "September would be ideal",
        "Six months",
        "Just me — one person",
        "Gym and wifi are must-haves",
        "Somewhere quiet please",
    ]

    events_by_turn: list[list[dict]] = []
    for turn in turns:
        events = await _send(client, sid, stok, turn)
        assert any(e["type"] == "user_message" for e in events)
        assert any(e["type"] == "assistant_message" for e in events)
        events_by_turn.append(events)

    # Confirm preferences filled correctly.
    last_prefs = next(
        (e["preferences"] for e in reversed(events_by_turn[-1]) if e["type"] == "preferences"),
        None,
    )
    assert last_prefs is not None
    assert last_prefs["budget_max"] == 900
    assert last_prefs["budget_period"] == "month"
    assert last_prefs["room_type"] == "studio"
    assert last_prefs["move_in_month"] == "September"
    assert last_prefs["duration_months"] == 6
    assert last_prefs["occupants"] == 1
    assert "gym" in last_prefs["facilities"]
    assert "wifi" in last_prefs["facilities"]
    assert "quiet" in last_prefs["lifestyle"]

    # Transcript visible in the dashboard.
    convs = await client.get("/api/v1/conversations", headers=_hdr(owner_token))
    assert convs.status_code == 200
    payload_list = convs.json()
    assert len(payload_list) == 1
    conv_summary = payload_list[0]
    # 8 user + 8 assistant = 16 messages.
    assert conv_summary["message_count"] == 16, conv_summary
    assert conv_summary["preferences"]["budget_max"] == 900

    detail = await client.get(f"/api/v1/conversations/{sid}", headers=_hdr(owner_token))
    assert detail.status_code == 200
    body = detail.json()
    assert len(body["messages"]) == 16
    # Every assistant message references the mock provider.
    assistant_msgs = [m for m in body["messages"] if m["role"] == "assistant"]
    assert assistant_msgs, "no assistant messages"
    assert all(m["model"] == "mock" for m in assistant_msgs)


async def test_transcript_tenant_isolation(client: AsyncClient) -> None:
    tok_a, slug_a = await _signup(client, "chat-a@example.com", "Chat A")
    tok_b, _ = await _signup(client, "chat-b@example.com", "Chat B")

    # Tenant A gets a public session and one turn.
    session = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug_a})).json()
    await _send(client, session["session_id"], session["session_token"], "Hi there")

    a_list = (await client.get("/api/v1/conversations", headers=_hdr(tok_a))).json()
    b_list = (await client.get("/api/v1/conversations", headers=_hdr(tok_b))).json()
    assert len(a_list) == 1
    assert b_list == []


async def test_grounded_answer_names_property_sources(client: AsyncClient) -> None:
    owner_token, slug = await _signup(client, "sources@example.com", "Source Co")
    prop = await client.post(
        "/api/v1/properties",
        json={"name": "Source House", "type": "student"},
        headers=_hdr(owner_token),
    )
    assert prop.status_code == 201, prop.text

    document = await client.post(
        f"/api/v1/properties/{prop.json()['id']}/documents",
        files={
            "file": (
                "guest-handbook.txt",
                b"Breakfast is served in the courtyard from 7 AM until 10 AM every day.",
                "text/plain",
            )
        },
        headers=_hdr(owner_token),
    )
    assert document.status_code == 201, document.text
    doc = document.json()
    await _embed_document_async(doc["id"], doc["tenant_id"])

    session = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug})).json()
    events = await _send(
        client,
        session["session_id"],
        session["session_token"],
        "What time is breakfast?",
    )

    source_event = next(event for event in events if event["type"] == "sources")
    assert source_event["sources"] == [
        {
            "document_id": doc["id"],
            "title": "guest-handbook.txt",
            "sections": [1],
        }
    ]


async def test_session_endpoint_rejects_unknown_tenant(client: AsyncClient) -> None:
    r = await client.post("/api/v1/chat/session", json={"tenant_slug": "does-not-exist"})
    assert r.status_code == 404


async def test_public_room_catalog_is_available_and_tenant_scoped(client: AsyncClient) -> None:
    token, slug = await _signup(client, "catalog@example.com", "Catalog Co")
    other_token, _other_slug = await _signup(client, "catalog-other@example.com", "Other Co")

    prop = (
        await client.post(
            "/api/v1/properties",
            json={
                "name": "Catalog House",
                "type": "student",
                "city": "Leeds",
                "postcode": "LS1 1AA",
                "description": "A central student residence.",
                "hero_image_url": "https://images.example.com/catalog-house.jpg",
            },
            headers=_hdr(token),
        )
    ).json()
    facilities = (await client.get("/api/v1/facilities", headers=_hdr(token))).json()
    wifi = next(f for f in facilities if f["key"] == "wifi")

    available = (
        await client.post(
            f"/api/v1/properties/{prop['id']}/rooms",
            json={
                "name": "City Studio",
                "room_type": "studio",
                "price_amount": "189.00",
                "price_period": "week",
                "size_sqm": "19.5",
                "facility_ids": [wifi["id"]],
            },
            headers=_hdr(token),
        )
    ).json()
    await client.post(
        f"/api/v1/properties/{prop['id']}/rooms",
        json={
            "name": "Unavailable Room",
            "room_type": "single",
            "price_amount": "99.00",
            "price_period": "week",
            "is_available": False,
        },
        headers=_hdr(token),
    )

    other_prop = (
        await client.post(
            "/api/v1/properties",
            json={"name": "Private Other House", "type": "student"},
            headers=_hdr(other_token),
        )
    ).json()
    await client.post(
        f"/api/v1/properties/{other_prop['id']}/rooms",
        json={
            "name": "Other Tenant Room",
            "room_type": "studio",
            "price_amount": "299.00",
            "price_period": "week",
        },
        headers=_hdr(other_token),
    )

    response = await client.get(f"/api/v1/chat/catalog/{slug}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["tenant_name"] == "Catalog Co"
    assert body["tenant_slug"] == slug
    assert [room["id"] for room in body["rooms"]] == [available["id"]]
    assert body["rooms"][0]["property_name"] == "Catalog House"
    assert body["rooms"][0]["property_city"] == "Leeds"
    assert body["rooms"][0]["property_hero_image_url"] == (
        "https://images.example.com/catalog-house.jpg"
    )
    assert body["rooms"][0]["facility_labels"] == ["Wi-Fi"]
    assert "tenant_id" not in body["rooms"][0]


async def test_public_room_catalog_rejects_unknown_tenant(client: AsyncClient) -> None:
    response = await client.get("/api/v1/chat/catalog/does-not-exist")
    assert response.status_code == 404


async def test_message_endpoint_requires_valid_token(client: AsyncClient) -> None:
    _tok, slug = await _signup(client, "tokentest@example.com", "Token Co")
    session = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug})).json()

    # Missing header.
    r = await client.post(f"/api/v1/chat/{session['session_id']}/message", json={"content": "hi"})
    assert r.status_code == 401

    # Wrong token.
    r = await client.post(
        f"/api/v1/chat/{session['session_id']}/message",
        json={"content": "hi"},
        headers={"X-Chat-Session-Token": "wrong-token"},
    )
    assert r.status_code == 404
