"""R2 storage backend, exercised against moto's S3 emulation.

Covers what the local backend cannot: that objects are actually written under
the expected key, that the URL we persist resolves back to the same bytes, that
a missing object is distinguishable from a transport failure, and that a URL
belonging to a different bucket or a previous R2_PUBLIC_BASE is refused rather
than silently mis-resolved.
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
def r2():
    """An R2Storage wired to a moto-backed S3, with the bucket created."""
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        yield R2Storage(bucket=BUCKET, public_base=PUBLIC_BASE, client=client), client


async def test_save_document_writes_object_and_returns_public_url(r2) -> None:
    storage, client = r2
    saved = await storage.save_document(TENANT, DOC, "house-rules.txt", TEXT, "text/plain")

    expected_key = f"{TENANT}/documents/{DOC.hex}.txt"
    assert saved.public_url == f"{PUBLIC_BASE}/{expected_key}"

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

    assert url.startswith(f"{PUBLIC_BASE}/{TENANT}/{ROOM}/")
    assert url.endswith(".png")

    key = url[len(PUBLIC_BASE) + 1 :]
    assert client.get_object(Bucket=BUCKET, Key=key)["Body"].read() == PNG


async def test_content_type_is_preserved_on_the_object(r2) -> None:
    """Served objects need the right type or browsers will download them."""
    storage, client = r2
    url = await storage.save_image(TENANT, ROOM, "room.png", PNG, "image/png")
    key = url[len(PUBLIC_BASE) + 1 :]
    assert client.head_object(Bucket=BUCKET, Key=key)["ContentType"] == "image/png"


async def test_missing_object_raises_document_not_found(r2) -> None:
    storage, _ = r2
    with pytest.raises(DocumentNotFoundError):
        await storage.read_document(f"{PUBLIC_BASE}/{TENANT}/documents/{uuid4().hex}.txt")


async def test_url_from_another_base_is_refused(r2) -> None:
    """A local-storage URL, or one from a previous R2_PUBLIC_BASE, must not be
    silently treated as a key in this bucket."""
    storage, _ = r2
    with pytest.raises(DocumentNotFoundError):
        await storage.read_document("http://localhost:8080/uploads/x/documents/y.txt")
    with pytest.raises(DocumentNotFoundError):
        await storage.read_document("https://old-domain.example.com/some/key.txt")


async def test_public_base_trailing_slash_does_not_double_up(r2) -> None:
    _, client = r2
    storage = R2Storage(bucket=BUCKET, public_base=PUBLIC_BASE + "/", client=client)
    saved = await storage.save_document(TENANT, DOC, "rules.txt", TEXT, "text/plain")
    assert "//" not in saved.public_url.replace("https://", "")
    assert await storage.read_document(saved.public_url) == TEXT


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
