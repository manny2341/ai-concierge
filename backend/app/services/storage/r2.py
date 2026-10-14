"""Cloudflare R2 storage. Enabled when the R2_* settings are populated.

R2 speaks the S3 API, so boto3 drives it with a custom ``endpoint_url``. Two
things differ from S3 proper and are easy to get wrong:

* R2 has no regions. The signing region must be the literal ``"auto"``.
* Buckets stay private. Database rows hold an ``r2://`` reference, and API
  responses turn that reference into a short-lived presigned GET URL.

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
from urllib.parse import unquote, urlparse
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
        public_base: str = "",
        signed_url_ttl_seconds: int = 900,
        client: Any | None = None,
    ) -> None:
        self._bucket = bucket
        # Legacy only: old rows may still contain a public custom-domain URL.
        self._public_base = public_base.rstrip("/")
        self._signed_url_ttl_seconds = signed_url_ttl_seconds
        self._client = client if client is not None else _client()

    # ── helpers ─────────────────────────────────────────────────────────────

    def _reference_for(self, key: str) -> str:
        return f"r2://{self._bucket}/{key}"

    def _key_from_url(self, source_url: str) -> str:
        """Recover the object key from a URL we previously handed out.

        New rows use ``r2://bucket/key``. Legacy public-base URLs and current
        presigned S3 URLs are accepted so existing rows and image-removal forms
        continue to work across the migration.
        """
        reference_prefix = f"r2://{self._bucket}/"
        if source_url.startswith(reference_prefix):
            return source_url[len(reference_prefix) :]

        base = f"{self._public_base}/"
        if self._public_base and source_url.startswith(base):
            return source_url[len(base) :]

        parsed = urlparse(source_url)
        endpoint = urlparse(get_settings().r2_endpoint)
        if parsed.scheme == "https" and parsed.netloc == f"{self._bucket}.{endpoint.netloc}":
            return unquote(parsed.path).lstrip("/")
        if parsed.scheme == "https" and parsed.netloc == endpoint.netloc:
            path = unquote(parsed.path).lstrip("/")
            bucket_prefix = f"{self._bucket}/"
            if path.startswith(bucket_prefix):
                return path[len(bucket_prefix) :]
        raise DocumentNotFoundError(f"{source_url!r} is not an object in bucket {self._bucket!r}")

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
        return self._reference_for(key)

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
        return SavedDocument(public_url=self._reference_for(key), local_path=None)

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

    def read_url(self, source_url: str) -> str:
        """Mint a browser URL without making the bucket public."""
        try:
            key = self._key_from_url(source_url)
        except DocumentNotFoundError:
            # Property hero images may legitimately be external URLs.
            return source_url
        return str(
            self._client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket, "Key": key},
                ExpiresIn=self._signed_url_ttl_seconds,
            )
        )

    def normalize_reference(self, source_url: str) -> str:
        try:
            return self._reference_for(self._key_from_url(source_url))
        except DocumentNotFoundError:
            return source_url
