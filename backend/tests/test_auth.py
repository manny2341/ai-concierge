"""End-to-end auth tests covering the Phase 4 acceptance gate.

Flow:
  1. Owner signs up → gets a token + workspace auto-provisioned.
  2. /tenants/current works with that token.
  3. Owner creates an invite for a manager.
  4. Manager accepts invite → gets their own token.
  5. Manager can also read /tenants/current — same tenant JSON.
  6. Only owner can create invites (RBAC).
"""

from __future__ import annotations

from uuid import uuid4

from httpx import AsyncClient

from app.auth.jwt import issue_dev_token


async def _signup(client: AsyncClient, email: str, workspace: str) -> tuple[str, str]:
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": "correct-horse-battery-staple",
            "full_name": "Owner McOwnerface",
            "workspace_name": workspace,
        },
    )
    assert r.status_code == 201, r.text
    payload = r.json()
    return payload["token"]["access_token"], payload["user"]["id"]


async def test_signup_creates_workspace_and_membership(client: AsyncClient) -> None:
    token, _user_id = await _signup(client, "owner@example.com", "Acme Rooms")

    r = await client.get("/api/v1/tenants/current", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    tenant = r.json()
    assert tenant["name"] == "Acme Rooms"
    assert tenant["slug"] == "acme-rooms"
    assert tenant["plan"] == "trial"


async def test_login_after_signup(client: AsyncClient) -> None:
    await _signup(client, "login@example.com", "Login Co")

    r = await client.post(
        "/api/v1/auth/login",
        json={"email": "login@example.com", "password": "correct-horse-battery-staple"},
    )
    assert r.status_code == 200
    assert r.json()["token"]["access_token"]


async def test_login_wrong_password_rejected(client: AsyncClient) -> None:
    await _signup(client, "bad@example.com", "Bad Co")

    r = await client.post(
        "/api/v1/auth/login",
        json={"email": "bad@example.com", "password": "wrong"},
    )
    assert r.status_code == 401


async def test_hosted_auth_bootstrap_is_idempotent(client: AsyncClient) -> None:
    subject = uuid4()
    token = issue_dev_token(user_id=str(subject), email="hosted@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    body = {"full_name": "Hosted Owner", "workspace_name": "Hosted Rooms"}

    first = await client.post("/api/v1/auth/bootstrap", json=body, headers=headers)
    assert first.status_code == 200, first.text
    second = await client.post("/api/v1/auth/bootstrap", json=body, headers=headers)
    assert second.status_code == 200, second.text
    assert second.json()["id"] == first.json()["id"]

    tenant = await client.get("/api/v1/tenants/current", headers=headers)
    assert tenant.status_code == 200, tenant.text
    assert tenant.json()["name"] == "Hosted Rooms"
    assert tenant.json()["plan"] == "trial"


async def test_invite_then_accept_end_to_end(client: AsyncClient) -> None:
    """The main Phase 4 gate: owner invites manager; both see the same tenant."""
    owner_token, _ = await _signup(client, "chef@example.com", "Kitchen Corp")

    # Owner reads their tenant.
    owner_view = (
        await client.get(
            "/api/v1/tenants/current", headers={"Authorization": f"Bearer {owner_token}"}
        )
    ).json()

    # Owner creates an invite.
    inv = await client.post(
        "/api/v1/invites",
        json={"email": "sous@example.com", "role": "manager"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert inv.status_code == 201, inv.text
    token = inv.json()["token"]

    # Public lookup exposes the invite metadata without auth.
    look = await client.get(f"/api/v1/invites/lookup/{token}")
    assert look.status_code == 200
    assert look.json()["email"] == "sous@example.com"
    assert look.json()["role"] == "manager"

    # Manager accepts.
    accept = await client.post(
        "/api/v1/invites/accept",
        json={"token": token, "password": "correct-horse-battery-staple", "full_name": "Sous Chef"},
    )
    assert accept.status_code == 201, accept.text
    manager_token = accept.json()["token"]["access_token"]

    # Manager reads the same tenant.
    manager_view = (
        await client.get(
            "/api/v1/tenants/current", headers={"Authorization": f"Bearer {manager_token}"}
        )
    ).json()
    assert manager_view["id"] == owner_view["id"], "manager must see owner's tenant"

    # Members endpoint lists both.
    members = (
        await client.get(
            "/api/v1/tenants/current/members",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
    ).json()
    assert {m["email"] for m in members} == {"chef@example.com", "sous@example.com"}
    roles = {m["email"]: m["role"] for m in members}
    assert roles["chef@example.com"] == "owner"
    assert roles["sous@example.com"] == "manager"


async def test_authenticated_identity_can_accept_invite(client: AsyncClient) -> None:
    owner_token, _ = await _signup(client, "host@example.com", "Hosted Team")
    invite = await client.post(
        "/api/v1/invites",
        json={"email": "hosted-manager@example.com", "role": "manager"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert invite.status_code == 201, invite.text

    manager_token = issue_dev_token(
        user_id=str(uuid4()),
        email="hosted-manager@example.com",
    )
    manager_headers = {"Authorization": f"Bearer {manager_token}"}
    accepted = await client.post(
        "/api/v1/invites/accept-authenticated",
        json={"token": invite.json()["token"], "full_name": "Hosted Manager"},
        headers=manager_headers,
    )
    assert accepted.status_code == 200, accepted.text

    tenant = await client.get("/api/v1/tenants/current", headers=manager_headers)
    assert tenant.status_code == 200, tenant.text
    assert tenant.json()["name"] == "Hosted Team"


async def test_manager_cannot_create_invite(client: AsyncClient) -> None:
    """RBAC — only owner can invite."""
    owner_token, _ = await _signup(client, "boss@example.com", "Boss Corp")
    inv = await client.post(
        "/api/v1/invites",
        json={"email": "worker@example.com", "role": "manager"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    manager_token = (
        await client.post(
            "/api/v1/invites/accept",
            json={
                "token": inv.json()["token"],
                "password": "correct-horse-battery-staple",
            },
        )
    ).json()["token"]["access_token"]

    r = await client.post(
        "/api/v1/invites",
        json={"email": "sneaky@example.com", "role": "manager"},
        headers={"Authorization": f"Bearer {manager_token}"},
    )
    assert r.status_code == 403


async def test_missing_bearer_rejected(client: AsyncClient) -> None:
    r = await client.get("/api/v1/tenants/current")
    assert r.status_code == 401
    assert r.headers.get("www-authenticate") == "Bearer"


async def test_invalid_token_rejected(client: AsyncClient) -> None:
    r = await client.get(
        "/api/v1/tenants/current", headers={"Authorization": "Bearer garbage.token.here"}
    )
    assert r.status_code == 401
