"""Storage interface and shared validation rules."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

ALLOWED_MIME = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
}
ALLOWED_DOC_MIME = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
    "text/plain",
    "text/markdown",
}
MAX_BYTES = 8 * 1024 * 1024  # 8 MB per image
MAX_DOC_BYTES = 32 * 1024 * 1024  # 32 MB per document


class StorageError(Exception):
    pass


class DocumentNotFoundError(StorageError):
    """The stored object is gone, or its URL does not belong to this backend."""


@dataclass
class SavedDocument:
    """Result of persisting a document.

    ``local_path`` is only meaningful for the LocalStorage backend. R2 leaves it
    ``None`` — workers must go through ``read_document`` rather than the
    filesystem, since nothing shares a disk with the API in production.
    """

    public_url: str
    local_path: str | None


def validate_image(content: bytes, content_type: str) -> None:
    if content_type not in ALLOWED_MIME:
        raise StorageError(f"content type '{content_type}' not allowed")
    if len(content) > MAX_BYTES:
        raise StorageError(f"file exceeds {MAX_BYTES} bytes")


def validate_document(content: bytes, content_type: str) -> None:
    if content_type not in ALLOWED_DOC_MIME:
        raise StorageError(f"content type '{content_type}' not allowed for documents")
    if len(content) > MAX_DOC_BYTES:
        raise StorageError(f"file exceeds {MAX_DOC_BYTES} bytes")


class Storage(Protocol):
    name: str

    async def save_image(
        self, tenant_id: UUID, room_id: UUID, filename: str, content: bytes, content_type: str
    ) -> str:
        """Persist an image and return its public URL."""
        ...

    async def save_document(
        self,
        tenant_id: UUID,
        document_id: UUID,
        filename: str,
        content: bytes,
        content_type: str,
    ) -> SavedDocument:
        """Persist a document and return where to find it later."""
        ...

    async def read_document(self, source_url: str) -> bytes:
        """Fetch a previously saved document back by the URL we stored for it.

        The ingestion worker uses this instead of touching the filesystem, so the
        same code path works whether the bytes live on local disk or in R2.
        """
        ...

    def read_url(self, source_url: str) -> str:
        """Return a browser-readable URL for a stored reference.

        Local storage references are already readable. Private object stores
        mint a short-lived signed URL each time a response is serialized.
        """
        ...

    def normalize_reference(self, source_url: str) -> str:
        """Turn a browser URL back into the stable reference persisted in DB."""
        ...
