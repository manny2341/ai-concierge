from __future__ import annotations

from typing import Any

from httpx import AsyncClient

from app.tasks.process_reconstruction import _process_reconstruction_async, process_reconstruction


async def _signup(client: AsyncClient, email: str, workspace: str) -> str:
    response = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": "correct-horse-battery-staple",
            "full_name": "Owner",
            "workspace_name": workspace,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["token"]["access_token"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _property_and_room(
    client: AsyncClient, token: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    prop_response = await client.post(
        "/api/v1/properties",
        json={"name": "Reconstruction House", "type": "residential"},
        headers=_headers(token),
    )
    assert prop_response.status_code == 201, prop_response.text
    prop = prop_response.json()
    room_response = await client.post(
        f"/api/v1/properties/{prop['id']}/rooms",
        json={
            "name": "Open-plan living room",
            "room_type": "studio",
            "price_amount": "500",
            "price_period": "month",
        },
        headers=_headers(token),
    )
    assert room_response.status_code == 201, room_response.text
    return prop, room_response.json()


async def _upload_capture_images(client: AsyncClient, token: str, room_id: str, count: int) -> None:
    png = bytes.fromhex(
        "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
        "1f15c4890000000d49444154789c62000100000005000100"
        "0d0a2db40000000049454e44ae426082"
    )
    for index in range(count):
        response = await client.post(
            f"/api/v1/rooms/{room_id}/images",
            files={"file": (f"capture-{index}.png", png, "image/png")},
            headers=_headers(token),
        )
        assert response.status_code == 201, response.text


async def test_reconstruction_requires_capture_coverage(client: AsyncClient) -> None:
    token = await _signup(client, "recon-low@example.com", "Recon Low")
    prop, _room = await _property_and_room(client, token)

    response = await client.post(
        f"/api/v1/properties/{prop['id']}/reconstructions", headers=_headers(token)
    )

    assert response.status_code == 422
    assert "Capture is not ready" in response.json()["detail"]


async def test_reconstruction_job_builds_private_manifest(
    client: AsyncClient, monkeypatch: Any
) -> None:
    token = await _signup(client, "recon-ready@example.com", "Recon Ready")
    prop, room = await _property_and_room(client, token)
    await _upload_capture_images(client, token, room["id"], 20)

    queued: list[tuple[str, str]] = []
    monkeypatch.setattr(
        process_reconstruction,
        "delay",
        lambda job_id, tenant_id: queued.append((job_id, tenant_id)),
    )
    response = await client.post(
        f"/api/v1/properties/{prop['id']}/reconstructions", headers=_headers(token)
    )

    assert response.status_code == 201, response.text
    created = response.json()
    assert created["status"] == "queued"
    assert created["source_image_count"] == 20
    assert queued and queued[0][0] == created["id"]

    duplicate = await client.post(
        f"/api/v1/properties/{prop['id']}/reconstructions", headers=_headers(token)
    )
    assert duplicate.status_code == 409

    await _process_reconstruction_async(created["id"], created["tenant_id"])
    detail = await client.get(f"/api/v1/reconstructions/{created['id']}", headers=_headers(token))
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["status"] == "awaiting_provider"
    assert payload["source_manifest"]["privacy"] == "private"
    assert payload["source_manifest"]["recommended_output"] == "gaussian_splat"
    assert len(payload["source_manifest"]["rooms"][0]["images"]) == 20

    listing = await client.get(
        f"/api/v1/properties/{prop['id']}/reconstructions", headers=_headers(token)
    )
    assert listing.status_code == 200
    assert listing.json()[0]["id"] == created["id"]
