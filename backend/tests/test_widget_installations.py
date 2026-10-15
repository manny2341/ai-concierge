import uuid

from httpx import AsyncClient


async def _signup(client: AsyncClient) -> tuple[str, str]:
    unique = uuid.uuid4().hex[:8]
    response = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": f"embed-{unique}@example.com",
            "password": "correct-horse-battery-staple",
            "workspace_name": f"Embed {unique}",
        },
    )
    assert response.status_code == 201
    token = response.json()["token"]["access_token"]
    tenant = await client.get(
        "/api/v1/tenants/current", headers={"Authorization": f"Bearer {token}"}
    )
    return token, tenant.json()["slug"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_widget_report_is_public_and_visible_to_tenant(client: AsyncClient) -> None:
    token, slug = await _signup(client)

    report = await client.post(
        "/api/v1/tenants/widget-installations",
        content=f'{{"tenant_slug":"{slug}","version":"1"}}',
        headers={"Content-Type": "text/plain", "Origin": "https://hotel.example"},
    )
    assert report.status_code == 204

    listing = await client.get(
        "/api/v1/tenants/current/widget-installations", headers=_auth(token)
    )
    assert listing.status_code == 200
    assert len(listing.json()) == 1
    assert listing.json()[0]["origin"] == "https://hotel.example"
    assert listing.json()[0]["version"] == "1"
    assert listing.json()[0]["first_seen"]
    assert listing.json()[0]["last_seen"]


async def test_repeat_report_updates_one_origin_and_referer_is_supported(
    client: AsyncClient,
) -> None:
    token, slug = await _signup(client)
    endpoint = "/api/v1/tenants/widget-installations"

    first = await client.post(
        endpoint,
        content=f'{{"tenant_slug":"{slug}","version":"1"}}',
        headers={"Content-Type": "text/plain", "Origin": "https://hotel.example"},
    )
    second = await client.post(
        endpoint,
        content=f'{{"tenant_slug":"{slug}","version":"2"}}',
        headers={"Content-Type": "text/plain", "Origin": "https://hotel.example"},
    )
    third = await client.post(
        endpoint,
        content=f'{{"tenant_slug":"{slug}","version":"1"}}',
        headers={"Content-Type": "text/plain", "Referer": "https://book.example/rooms/1"},
    )
    assert first.status_code == second.status_code == third.status_code == 204

    rows = (
        await client.get(
            "/api/v1/tenants/current/widget-installations", headers=_auth(token)
        )
    ).json()
    assert len(rows) == 2
    hotel = next(row for row in rows if row["origin"] == "https://hotel.example")
    assert hotel["version"] == "2"
    assert any(row["origin"] == "https://book.example" for row in rows)


async def test_report_rejects_unverifiable_or_unknown_installations(client: AsyncClient) -> None:
    _token, slug = await _signup(client)
    endpoint = "/api/v1/tenants/widget-installations"

    missing_origin = await client.post(
        endpoint,
        content=f'{{"tenant_slug":"{slug}","version":"1"}}',
        headers={"Content-Type": "text/plain"},
    )
    unknown = await client.post(
        endpoint,
        content='{"tenant_slug":"does-not-exist","version":"1"}',
        headers={"Content-Type": "text/plain", "Origin": "https://hotel.example"},
    )
    oversized = await client.post(
        endpoint,
        content='{"tenant_slug":"' + ("x" * 2100) + '"}',
        headers={"Content-Type": "text/plain", "Origin": "https://hotel.example"},
    )
    assert missing_origin.status_code == 400
    assert unknown.status_code == 404
    assert oversized.status_code == 413


async def test_installation_listing_requires_authentication(client: AsyncClient) -> None:
    response = await client.get("/api/v1/tenants/current/widget-installations")
    assert response.status_code == 401
