"""Phase 5 gate coverage: property + room CRUD end-to-end, plus RLS isolation."""

from __future__ import annotations

from httpx import AsyncClient


async def _signup(client: AsyncClient, email: str, workspace: str) -> str:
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
    return r.json()["token"]["access_token"]


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_create_list_get_property(client: AsyncClient) -> None:
    token = await _signup(client, "p1@example.com", "P1 Co")

    body = {"name": "Steady Manor Bradford", "type": "student", "city": "Bradford"}
    r = await client.post("/api/v1/properties", json=body, headers=_h(token))
    assert r.status_code == 201, r.text
    prop = r.json()
    assert prop["name"] == "Steady Manor Bradford"
    assert prop["room_count"] == 0

    listing = (await client.get("/api/v1/properties", headers=_h(token))).json()
    assert len(listing) == 1

    detail = (await client.get(f"/api/v1/properties/{prop['id']}", headers=_h(token))).json()
    assert detail["id"] == prop["id"]


async def test_property_isolation_between_tenants(client: AsyncClient) -> None:
    a = await _signup(client, "a@example.com", "A Co")
    b = await _signup(client, "b@example.com", "B Co")

    await client.post(
        "/api/v1/properties", json={"name": "Alpha House", "type": "student"}, headers=_h(a)
    )

    a_list = (await client.get("/api/v1/properties", headers=_h(a))).json()
    b_list = (await client.get("/api/v1/properties", headers=_h(b))).json()

    assert len(a_list) == 1
    assert len(b_list) == 0, "tenant B must not see tenant A's properties"


async def test_room_crud_with_facilities(client: AsyncClient) -> None:
    token = await _signup(client, "r@example.com", "Room Co")
    prop = (
        await client.post(
            "/api/v1/properties",
            json={"name": "House", "type": "student"},
            headers=_h(token),
        )
    ).json()

    # Pull a couple of global facility ids.
    facilities = (await client.get("/api/v1/facilities", headers=_h(token))).json()
    assert len(facilities) >= 5, "seed migration should have installed global facilities"
    picked_ids = [f["id"] for f in facilities[:3]]

    room_body = {
        "name": "Room 101",
        "room_type": "en_suite",
        "price_amount": "149.00",
        "price_period": "week",
        "facility_ids": picked_ids,
    }
    r = await client.post(
        f"/api/v1/properties/{prop['id']}/rooms", json=room_body, headers=_h(token)
    )
    assert r.status_code == 201, r.text
    room = r.json()
    assert set(room["facility_ids"]) == set(picked_ids)

    # Property now reports room_count=1.
    detail = (await client.get(f"/api/v1/properties/{prop['id']}", headers=_h(token))).json()
    assert detail["room_count"] == 1

    # Update: change price + swap one facility.
    new_facility_ids = [*picked_ids[:2], facilities[3]["id"]]
    upd = await client.patch(
        f"/api/v1/rooms/{room['id']}",
        json={"price_amount": "179.00", "facility_ids": new_facility_ids},
        headers=_h(token),
    )
    assert upd.status_code == 200
    assert set(upd.json()["facility_ids"]) == set(new_facility_ids)
    assert upd.json()["price_amount"] == "179.00"

    # Delete: soft delete, then list is empty.
    dele = await client.delete(f"/api/v1/rooms/{room['id']}", headers=_h(token))
    assert dele.status_code == 204
    remaining = (
        await client.get(f"/api/v1/properties/{prop['id']}/rooms", headers=_h(token))
    ).json()
    assert remaining == []


async def test_image_upload(client: AsyncClient) -> None:
    token = await _signup(client, "img@example.com", "Img Co")
    prop = (
        await client.post(
            "/api/v1/properties",
            json={"name": "House", "type": "student"},
            headers=_h(token),
        )
    ).json()
    room = (
        await client.post(
            f"/api/v1/properties/{prop['id']}/rooms",
            json={
                "name": "R",
                "room_type": "studio",
                "price_amount": "200",
                "price_period": "week",
            },
            headers=_h(token),
        )
    ).json()

    # 1x1 transparent PNG.
    png = bytes.fromhex(
        "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
        "1f15c4890000000d49444154789c62000100000005000100"
        "0d0a2db40000000049454e44ae426082"
    )
    files = {"file": ("tiny.png", png, "image/png")}
    r = await client.post(f"/api/v1/rooms/{room['id']}/images", files=files, headers=_h(token))
    assert r.status_code == 201, r.text
    assert len(r.json()["images"]) == 1
    assert r.json()["images"][0].endswith(".png")

    property_image = await client.post(
        f"/api/v1/properties/{prop['id']}/hero-image",
        files=files,
        headers=_h(token),
    )
    assert property_image.status_code == 201, property_image.text
    assert property_image.json()["hero_image_url"].endswith(".png")


async def test_write_rbac_blocks_viewer(client: AsyncClient) -> None:
    """A user with `viewer` role can list but cannot create."""
    owner = await _signup(client, "viewrbac-owner@example.com", "V Co")
    # Invite a viewer.
    inv = await client.post(
        "/api/v1/invites",
        json={"email": "viewer@example.com", "role": "viewer"},
        headers=_h(owner),
    )
    viewer_token = (
        await client.post(
            "/api/v1/invites/accept",
            json={"token": inv.json()["token"], "password": "correct-horse-battery-staple"},
        )
    ).json()["token"]["access_token"]

    # Owner creates a property so viewer has something to list.
    await client.post(
        "/api/v1/properties", json={"name": "Only owner-made", "type": "student"}, headers=_h(owner)
    )

    listing = await client.get("/api/v1/properties", headers=_h(viewer_token))
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    forbidden = await client.post(
        "/api/v1/properties",
        json={"name": "Sneaky", "type": "student"},
        headers=_h(viewer_token),
    )
    assert forbidden.status_code == 403
