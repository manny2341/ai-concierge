"""Cloudflare R2 storage. Enabled when the R2_* settings are populated.

R2 speaks the S3 API, so boto3 drives it with a custom ``endpoint_url``. Two
things differ from S3 proper and are easy to get wrong:

* R2 has no regions. The signing region must be the literal ``"auto"``.
* Buckets are private by default and the S3 endpoint is not a public read URL.
  Serving a stored object therefore needs either a bucket custom domain or the
  bucket's ``r2.dev`` address, configured as ``R2_PUBLIC_BASE``.

boto3 is synchronous, so every call is pushed to a worker thread — blocking the
event loop inside a request handler would stall every other connection the
process is serving.
"""

from __future__ import annotations

import asyncio
import mimetypes
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.config import get_settings
from app.services.storage.base import (
    DocumentNotFoundError,
    SavedDocument,
    StorageError,
    validate_document,
    validate_image,
)

if TYPE_CHECKING:  # pragma: no cover - typing only
    pass


@lru_cache
def _client() -> Any:
    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.r2_endpoint,
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
        region_name="auto",
        config=Config(
            signature_version="s3v4",
            retries={"max_attempts": 3, "mode": "standard"},
            connect_timeout=5,
            read_timeout=30,
        ),
    )


class R2Storage:
    name = "r2"

    def __init__(
        self,
        *,
        bucket: str,
        public_base: str,
        client: Any | None = None,
    ) -> None:
        self._bucket = bucket
        # Trailing slashes would double up when composing object URLs.
        self._public_base = public_base.rstrip("/")
        self._client = client if client is not None else _client()

    # ── helpers ─────────────────────────────────────────────────────────────

    def _url_for(self, key: str) -> str:
        return f"{self._public_base}/{key}"

    def _key_from_url(self, source_url: str) -> str:
        """Recover the object key from a URL we previously handed out.

        Only ``source_url`` is persisted, so the key is derived rather than
        stored. A URL from another backend (or from a previous R2_PUBLIC_BASE)
        will not match, and is reported rather than guessed at.
        """
        base = f"{self._public_base}/"
        if source_url.startswith(base):
            return source_url[len(base) :]
        raise DocumentNotFoundError(
            f"{source_url!r} is not an object in this bucket (expected prefix {base!r})"
        )

    async def _put(self, key: str, content: bytes, content_type: str) -> None:
        def _call() -> None:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=content,
                ContentType=content_type,
            )

        try:
            await asyncio.to_thread(_call)
        except ClientError as e:
            raise StorageError(f"R2 upload failed for {key}: {e}") from e

    # ── Storage protocol ────────────────────────────────────────────────────

    async def save_image(
        self,
        tenant_id: UUID,
        room_id: UUID,
        filename: str,
        content: bytes,
        content_type: str,
    ) -> str:
        validate_image(content, content_type)
        ext = mimetypes.guess_extension(content_type) or ".bin"
        key = f"{tenant_id}/{room_id}/{uuid4().hex}{ext}"
        await self._put(key, content, content_type)
        return self._url_for(key)

    async def save_document(
        self,
        tenant_id: UUID,
        document_id: UUID,
        filename: str,
        content: bytes,
        content_type: str,
    ) -> SavedDocument:
        validate_document(content, content_type)
        ext = mimetypes.guess_extension(content_type) or Path(filename).suffix or ".bin"
        key = f"{tenant_id}/documents/{document_id.hex}{ext}"
        await self._put(key, content, content_type)
        # No local_path: the worker has no shared disk and must read_document.
        return SavedDocument(public_url=self._url_for(key), local_path=None)

    async def read_document(self, source_url: str) -> bytes:
        key = self._key_from_url(source_url)

        def _call() -> bytes:
            resp = self._client.get_object(Bucket=self._bucket, Key=key)
            body: bytes = resp["Body"].read()
            return body

        try:
            return await asyncio.to_thread(_call)
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code", "")
            if code in {"NoSuchKey", "404", "NotFound"}:
                raise DocumentNotFoundError(f"no object at {key}") from e
            raise StorageError(f"R2 download failed for {key}: {e}") from e
