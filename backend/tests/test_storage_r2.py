"""R2 storage backend, exercised against moto's S3 emulation.

Covers what the local backend cannot: that objects are actually written under
the expected key, that the private reference we persist resolves back to the
same bytes, and that browser reads use short-lived presigned URLs.
"""

from __future__ import annotations

from uuid import uuid4

import boto3
import pytest
from moto import mock_aws

from app.services.storage.base import DocumentNotFoundError, StorageError
from app.services.storage.r2 import R2Storage

BUCKET = "ai-concierge-test"
PUBLIC_BASE = "https://files.example.com"

TENANT = uuid4()
ROOM = uuid4()
DOC = uuid4()

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
TEXT = b"Pets are not permitted in any studio room.\n"


@pytest.fixture
def r2(monkeypatch: pytest.MonkeyPatch):
    """An R2Storage wired to a moto-backed S3, with the bucket created."""
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        settings = type("S", (), {"r2_endpoint": client.meta.endpoint_url})()
        monkeypatch.setattr("app.services.storage.r2.get_settings", lambda: settings)
        yield R2Storage(bucket=BUCKET, public_base=PUBLIC_BASE, client=client), client


async def test_save_document_writes_object_and_returns_private_reference(r2) -> None:
    storage, client = r2
    saved = await storage.save_document(TENANT, DOC, "house-rules.txt", TEXT, "text/plain")

    expected_key = f"{TENANT}/documents/{DOC.hex}.txt"
    assert saved.public_url == f"r2://{BUCKET}/{expected_key}"

    # local_path must be None — the worker has no shared disk in production.
    assert saved.local_path is None

    body = client.get_object(Bucket=BUCKET, Key=expected_key)["Body"].read()
    assert body == TEXT


async def test_round_trip_through_the_stored_url(r2) -> None:
    """The URL we persist in documents.source_url must be readable back."""
    storage, _ = r2
    saved = await storage.save_document(TENANT, DOC, "rules.txt", TEXT, "text/plain")
    assert await storage.read_document(saved.public_url) == TEXT


async def test_save_image_keys_by_tenant_and_room(r2) -> None:
    storage, client = r2
    url = await storage.save_image(TENANT, ROOM, "room.png", PNG, "image/png")

    assert url.startswith(f"r2://{BUCKET}/{TENANT}/{ROOM}/")
    assert url.endswith(".png")

    key = url[len(f"r2://{BUCKET}/") :]
    assert client.get_object(Bucket=BUCKET, Key=key)["Body"].read() == PNG


async def test_content_type_is_preserved_on_the_object(r2) -> None:
    """Served objects need the right type or browsers will download them."""
    storage, client = r2
    url = await storage.save_image(TENANT, ROOM, "room.png", PNG, "image/png")
    key = url[len(f"r2://{BUCKET}/") :]
    assert client.head_object(Bucket=BUCKET, Key=key)["ContentType"] == "image/png"


async def test_missing_object_raises_document_not_found(r2) -> None:
    storage, _ = r2
    with pytest.raises(DocumentNotFoundError):
        await storage.read_document(f"r2://{BUCKET}/{TENANT}/documents/{uuid4().hex}.txt")


async def test_url_from_another_base_is_refused(r2) -> None:
    storage, _ = r2
    with pytest.raises(DocumentNotFoundError):
        await storage.read_document("http://localhost:8080/uploads/x/documents/y.txt")
    with pytest.raises(DocumentNotFoundError):
        await storage.read_document("r2://another-bucket/some/key.txt")


async def test_legacy_public_base_remains_readable(r2) -> None:
    _, client = r2
    storage = R2Storage(bucket=BUCKET, public_base=PUBLIC_BASE + "/", client=client)
    saved = await storage.save_document(TENANT, DOC, "rules.txt", TEXT, "text/plain")
    key = saved.public_url[len(f"r2://{BUCKET}/") :]
    assert await storage.read_document(f"{PUBLIC_BASE}/{key}") == TEXT


async def test_read_url_is_presigned_and_normalizes_back_to_reference(r2) -> None:
    storage, _ = r2
    saved = await storage.save_document(TENANT, DOC, "rules.txt", TEXT, "text/plain")
    signed = storage.read_url(saved.public_url)
    assert signed.startswith("https://")
    assert "Signature=" in signed
    assert storage.normalize_reference(signed) == saved.public_url


async def test_validation_runs_before_any_upload(r2) -> None:
    """A rejected file must not leave a partial object behind."""
    storage, client = r2

    with pytest.raises(StorageError):
        await storage.save_image(TENANT, ROOM, "evil.svg", b"<svg/>", "image/svg+xml")
    with pytest.raises(StorageError):
        await storage.save_document(TENANT, DOC, "big.txt", b"x" * (33 * 1024 * 1024), "text/plain")

    assert "Contents" not in client.list_objects_v2(Bucket=BUCKET)


async def test_upload_failure_surfaces_as_storage_error() -> None:
    """A bucket that does not exist must raise StorageError, not ClientError."""
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        storage = R2Storage(bucket="never-created", public_base=PUBLIC_BASE, client=client)
        with pytest.raises(StorageError):
            await storage.save_document(TENANT, DOC, "rules.txt", TEXT, "text/plain")
