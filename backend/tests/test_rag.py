"""End-to-end RAG tests using the fake embedder.

Skips the Celery worker — the tests call the ingestion task's async body
directly so pytest doesn't need Redis broker traffic.
"""

from __future__ import annotations

from httpx import AsyncClient

from app.tasks.embed_document import _embed_document_async


async def _signup(client: AsyncClient, email: str, workspace: str) -> str:
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": "correct-horse-battery-staple",
            "full_name": "RAG User",
            "workspace_name": workspace,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["token"]["access_token"]


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_property(client: AsyncClient, token: str, name: str = "House") -> str:
    r = await client.post(
        "/api/v1/properties",
        json={"name": name, "type": "student"},
        headers=_h(token),
    )
    assert r.status_code == 201
    return r.json()["id"]


HOUSE_RULES = """
Welcome to Steady Manor.

Pets policy
We do not allow pets in the residence. This includes cats, dogs, birds, or
reptiles. Service animals are welcome and exempt from this rule.

Quiet hours
Quiet hours run from 10 PM until 7 AM. During these hours please keep noise
to a minimum out of respect for other residents.

Guest policy
Overnight guests are permitted for up to three consecutive nights. Guests
must be registered at the reception desk on arrival.

Gym access
The gym is open 24 hours a day. Please wipe down equipment after use and
return weights to the rack.

Study rooms
Study rooms may be booked in advance via the resident portal. Bookings are
limited to two hours per resident per day.
"""


async def test_ingest_and_search_returns_pet_policy(client: AsyncClient) -> None:
    token = await _signup(client, "rag@example.com", "RAG Co")
    prop_id = await _create_property(client, token)

    # Upload the house rules as plain text (avoids pypdf dependency in tests).
    files = {"file": ("house-rules.txt", HOUSE_RULES.encode(), "text/plain")}
    r = await client.post(
        f"/api/v1/properties/{prop_id}/documents",
        files=files,
        headers=_h(token),
    )
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["status"] == "pending"

    # Run the ingestion task directly (skip Celery broker in tests).
    await _embed_document_async(doc["id"], doc["tenant_id"])

    # Poll the doc to confirm status flipped to `ready`.
    detail = (await client.get(f"/api/v1/documents/{doc['id']}", headers=_h(token))).json()
    assert detail["status"] == "ready", detail
    assert detail["metadata"].get("chunk_count", 0) >= 1

    # Ask the question the gate specifies.
    hits = (
        await client.get("/api/v1/rag/search", params={"q": "pet policy"}, headers=_h(token))
    ).json()
    assert hits, "search returned no hits"
    top = hits[0]
    assert "pet" in top["content"].lower(), top["content"]
    assert top["document_title"] == "house-rules.txt"


async def test_search_isolates_tenants(client: AsyncClient) -> None:
    """Tenant B searching must not see tenant A's chunks."""
    tok_a = await _signup(client, "a@rag.example.com", "A Co")
    tok_b = await _signup(client, "b@rag.example.com", "B Co")

    prop_a = await _create_property(client, tok_a, "A House")
    files = {"file": ("secret.txt", HOUSE_RULES.encode(), "text/plain")}
    doc = (await client.post(
        f"/api/v1/properties/{prop_a}/documents", files=files, headers=_h(tok_a)
    )).json()
    await _embed_document_async(doc["id"], doc["tenant_id"])

    a_hits = (
        await client.get("/api/v1/rag/search", params={"q": "pet"}, headers=_h(tok_a))
    ).json()
    b_hits = (
        await client.get("/api/v1/rag/search", params={"q": "pet"}, headers=_h(tok_b))
    ).json()
    assert len(a_hits) > 0
    assert b_hits == [], "tenant B must not see tenant A's document chunks"
