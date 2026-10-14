"""Full ingestion path with R2 as the storage backend.

The unit tests in test_storage_r2.py check R2Storage in isolation. This checks
the thing Stage 2.3 actually exists to guarantee: a document uploaded through
the API lands in the bucket, and the ingestion worker reads it back out of the
bucket — never off a local disk. That is the property Railway's ephemeral
filesystem breaks, and it cannot be verified with LocalStorage.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import boto3
import pytest
from httpx import AsyncClient
from moto import mock_aws

import app.services.storage as storage_module
from app.services.storage.r2 import R2Storage
from app.tasks.embed_document import _embed_document_async

BUCKET = "ai-concierge-ingest-test"
PUBLIC_BASE = "https://files.example.com"

HOUSE_RULES = b"""
Pets policy
We do not allow pets in the residence. Service animals are welcome.

Quiet hours
Quiet hours run from 10 PM until 7 AM.
"""


@pytest.fixture
def r2_backend(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """Point the whole app at an R2 backend over moto's S3."""
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        backend = R2Storage(bucket=BUCKET, public_base=PUBLIC_BASE, client=client)

        # Both the endpoint and the worker resolve storage through get_storage.
        monkeypatch.setattr(storage_module, "get_storage", lambda: backend)
        monkeypatch.setattr("app.api.v1.endpoints.documents.get_storage", lambda: backend)
        monkeypatch.setattr("app.tasks.embed_document.get_storage", lambda: backend)
        yield client


async def _signup(client: AsyncClient) -> str:
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": "r2-ingest@example.com",
            "password": "correct-horse-battery-staple",
            "full_name": "R2 User",
            "workspace_name": "R2 Co",
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["token"]["access_token"]


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_upload_lands_in_bucket_and_worker_reads_it_back(
    client: AsyncClient, r2_backend: Any
) -> None:
    token = await _signup(client)
    prop_id = (
        await client.post(
            "/api/v1/properties", json={"name": "R2 House", "type": "student"}, headers=_h(token)
        )
    ).json()["id"]

    r = await client.post(
        f"/api/v1/properties/{prop_id}/documents",
        files={"file": ("house-rules.txt", HOUSE_RULES, "text/plain")},
        headers=_h(token),
    )
    assert r.status_code == 201, r.text
    doc = r.json()

    # API responses receive a short-lived read URL while the DB keeps an r2:// ref.
    assert "Signature=" in doc["source_url"], doc["source_url"]
    assert "/uploads/" not in doc["source_url"]

    # The bytes are really in the bucket.
    key = f"{doc['tenant_id']}/documents/{doc['id'].replace('-', '')}.txt"
    assert r2_backend.get_object(Bucket=BUCKET, Key=key)["Body"].read() == HOUSE_RULES

    # The worker ingests straight from R2.
    await _embed_document_async(doc["id"], doc["tenant_id"])

    detail = (await client.get(f"/api/v1/documents/{doc['id']}", headers=_h(token))).json()
    assert detail["status"] == "ready", detail
    assert detail["metadata"].get("chunk_count", 0) >= 1

    hits = (
        await client.get("/api/v1/rag/search", params={"q": "pet policy"}, headers=_h(token))
    ).json()
    assert hits, "search returned no hits"
    assert "pet" in hits[0]["content"].lower()


async def test_ingestion_does_not_touch_the_local_upload_root(
    client: AsyncClient, r2_backend: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With R2 active, nothing in the path may consult the local upload root.

    Asserted by making upload_root() itself raise: settings are lru_cached, so
    overriding the env var here would do nothing and the test would pass
    whatever the code did.
    """
    calls: list[str] = []

    def _boom() -> Any:
        calls.append("upload_root")
        raise AssertionError("local upload root consulted while R2 is active")

    monkeypatch.setattr("app.services.storage.local.upload_root", _boom)

    token = await _signup(client)
    prop_id = (
        await client.post(
            "/api/v1/properties", json={"name": "R2 House", "type": "student"}, headers=_h(token)
        )
    ).json()["id"]

    doc = (
        await client.post(
            f"/api/v1/properties/{prop_id}/documents",
            files={"file": ("rules.txt", HOUSE_RULES, "text/plain")},
            headers=_h(token),
        )
    ).json()

    await _embed_document_async(doc["id"], doc["tenant_id"])
    detail = (await client.get(f"/api/v1/documents/{doc['id']}", headers=_h(token))).json()
    assert detail["status"] == "ready", detail
    assert calls == [], "ingestion reached for the local filesystem"


async def test_missing_object_marks_the_document_failed(
    client: AsyncClient, r2_backend: Any
) -> None:
    """If the object is deleted before ingestion, the task must record a clear
    failure rather than raising out of the worker."""
    token = await _signup(client)
    prop_id = (
        await client.post(
            "/api/v1/properties", json={"name": "R2 House", "type": "student"}, headers=_h(token)
        )
    ).json()["id"]

    doc = (
        await client.post(
            f"/api/v1/properties/{prop_id}/documents",
            files={"file": ("rules.txt", HOUSE_RULES, "text/plain")},
            headers=_h(token),
        )
    ).json()

    key = f"{doc['tenant_id']}/documents/{doc['id'].replace('-', '')}.txt"
    r2_backend.delete_object(Bucket=BUCKET, Key=key)

    await _embed_document_async(doc["id"], doc["tenant_id"])

    detail = (await client.get(f"/api/v1/documents/{doc['id']}", headers=_h(token))).json()
    assert detail["status"] == "failed", detail
    assert "error" in detail["metadata"], detail["metadata"]
