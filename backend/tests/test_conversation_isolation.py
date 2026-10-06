"""Cross-tenant isolation for the conversation endpoints.

``list_conversations`` issues no explicit WHERE tenant_id — isolation rests
entirely on the ``tenant_isolation`` RLS policy, and ``conversations`` carries a
second, permissive policy (``session_token_lookup``) for the public chat widget.
RLS policies are OR'd, so a mistake in either one exposes other tenants' guests.

test_chat.py's existing isolation test only ever has one tenant's conversation in
the table, so it cannot distinguish "scoped correctly" from "nothing else there".
These tests put a second tenant's live conversation in the table first.
"""

from __future__ import annotations

from httpx import AsyncClient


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
    token = r.json()["token"]["access_token"]
    slug = (
        await client.get("/api/v1/tenants/current", headers={"Authorization": f"Bearer {token}"})
    ).json()["slug"]
    return token, slug


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _converse(client: AsyncClient, slug: str, content: str) -> tuple[str, str]:
    """Open a public chat session for a tenant and send one turn."""
    s = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug})).json()
    async with client.stream(
        "POST",
        f"/api/v1/chat/{s['session_id']}/message",
        json={"content": content},
        headers={"X-Chat-Session-Token": s["session_token"]},
    ) as resp:
        assert resp.status_code == 200, await resp.aread()
        async for _ in resp.aiter_lines():
            pass
    return s["session_id"], s["session_token"]


async def test_list_excludes_other_tenants_conversations(client: AsyncClient) -> None:
    """Both tenants hold live conversations; each must see only its own."""
    tok_a, slug_a = await _signup(client, "iso-a@example.com", "Iso A")
    tok_b, slug_b = await _signup(client, "iso-b@example.com", "Iso B")

    await _converse(client, slug_a, "Looking for a studio")
    await _converse(client, slug_b, "Looking for an en suite")
    await _converse(client, slug_b, "Second B enquiry")

    a_list = (await client.get("/api/v1/conversations", headers=_hdr(tok_a))).json()
    b_list = (await client.get("/api/v1/conversations", headers=_hdr(tok_b))).json()

    assert len(a_list) == 1, a_list
    assert len(b_list) == 2, b_list

    a_tenants = {c["tenant_id"] for c in a_list}
    b_tenants = {c["tenant_id"] for c in b_list}
    assert len(a_tenants) == 1 and len(b_tenants) == 1
    assert a_tenants.isdisjoint(b_tenants)


async def test_detail_rejects_other_tenants_conversation(client: AsyncClient) -> None:
    tok_a, _slug_a = await _signup(client, "iso-detail-a@example.com", "Iso Detail A")
    _tok_b, slug_b = await _signup(client, "iso-detail-b@example.com", "Iso Detail B")

    b_session_id, _ = await _converse(client, slug_b, "B's private enquiry")

    r = await client.get(f"/api/v1/conversations/{b_session_id}", headers=_hdr(tok_a))
    assert r.status_code == 404, r.text


async def test_chat_session_token_does_not_widen_dashboard_reads(
    client: AsyncClient,
) -> None:
    """A live public chat session must not make its conversation visible to
    another tenant's dashboard via the session_token_lookup policy."""
    tok_a, _slug_a = await _signup(client, "iso-tok-a@example.com", "Iso Tok A")
    _tok_b, slug_b = await _signup(client, "iso-tok-b@example.com", "Iso Tok B")

    # B's session is the most recent thing the backend touched.
    await _converse(client, slug_b, "B enquiry right before A reads")

    a_list = (await client.get("/api/v1/conversations", headers=_hdr(tok_a))).json()
    assert a_list == [], a_list
