"""Regression tests: RLS session settings must be parameterised.

The ``accept_by_token`` policy from migration 0002 gates SELECT on ``invites``
by comparing the row's token to ``current_setting('app.accepting_invite_token')``.
That setting used to be written with an f-string:

    SET LOCAL app.accepting_invite_token = '{token}'

``/invites/lookup/{token}`` is a public endpoint and the token is entirely
attacker-supplied, so a quote in it terminated the literal and injected SQL into
the statement that drives row-level security. These tests pin the fix: a hostile
token is treated as an opaque value that simply does not match any invite.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

# Each ends the quoted literal and tries to append something harmful.
HOSTILE_TOKENS = [
    "' OR '1'='1",
    "x'; SET LOCAL app.current_tenant_id = '00000000-0000-0000-0000-000000000000",
    "x'; DROP TABLE invites; --",
    "x' UNION SELECT token FROM invites --",
    "'",
    "a'--",
]


@pytest.mark.parametrize("token", HOSTILE_TOKENS)
async def test_invite_lookup_rejects_injection(client: AsyncClient, token: str) -> None:
    """A hostile token must miss cleanly, never 500 and never match a row."""
    r = await client.get("/api/v1/invites/lookup/" + token)
    assert r.status_code == 404, r.text


@pytest.mark.parametrize("token", HOSTILE_TOKENS)
async def test_invite_accept_rejects_injection(client: AsyncClient, token: str) -> None:
    r = await client.post(
        "/api/v1/invites/accept",
        json={
            "token": token,
            "password": "correct-horse-battery-staple",
            "full_name": "Injection Tester",
        },
    )
    assert r.status_code in (400, 404, 422), r.text


async def test_invites_table_survives_injection_attempt(client: AsyncClient) -> None:
    """A DROP TABLE payload must leave the schema intact."""
    await client.get("/api/v1/invites/lookup/x'; DROP TABLE invites; --")

    # A normal signup exercises the invites table; it would fail if the table
    # had been dropped by the payload above.
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": "after-injection@example.com",
            "password": "correct-horse-battery-staple",
            "full_name": "Still Here",
            "workspace_name": "Post Injection Ltd",
        },
    )
    assert r.status_code == 201, r.text

    token = r.json()["token"]["access_token"]
    inv = await client.post(
        "/api/v1/invites",
        json={"email": "invitee@example.com", "role": "manager"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert inv.status_code == 201, inv.text


async def test_chat_session_token_rejects_injection(client: AsyncClient) -> None:
    """The public chat path writes app.chat_session_token the same way."""
    r = await client.post(
        "/api/v1/chat/messages",
        json={"session_token": "x' OR '1'='1", "content": "hello"},
    )
    assert r.status_code in (401, 403, 404, 422), r.text
