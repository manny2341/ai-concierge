"""File storage abstraction.

In dev mode (no R2 credentials), files land under the ``UPLOAD_ROOT`` setting
(``/app/uploads`` in the container) and are served via a FastAPI static mount.
Public URL points at localhost.

When R2 credentials are configured, this module's `save` will upload to R2
and return the public bucket URL. That path is a stub for Phase 10.
"""

from __future__ import annotations

import mimetypes
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4

from app.config import get_settings

UPLOAD_URL_PREFIX = "/uploads"


def upload_root() -> Path:
    """Filesystem root for dev uploads, from settings so it can be relocated."""
    return Path(get_settings().upload_root)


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


@dataclass
class SavedDocument:
    """Result of persisting a document. `local_path` is only meaningful for the
    LocalStorage backend — Celery workers read it there. R2 will fill in a
    signed download URL instead."""

    public_url: str
    local_path: str | None


class Storage(Protocol):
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


class LocalStorage:
    def __init__(self, base_dir: Path | None = None, url_prefix: str = UPLOAD_URL_PREFIX) -> None:
        base_dir = base_dir if base_dir is not None else upload_root()
        self._base = base_dir
        self._url_prefix = url_prefix
        self._base.mkdir(parents=True, exist_ok=True)

    def _public_base(self) -> str:
        settings = get_settings()
        return getattr(settings, "public_api_base", "") or "http://localhost:8080"

    async def save_image(
        self,
        tenant_id: UUID,
        room_id: UUID,
        filename: str,
        content: bytes,
        content_type: str,
    ) -> str:
        if content_type not in ALLOWED_MIME:
            raise StorageError(f"content type '{content_type}' not allowed")
        if len(content) > MAX_BYTES:
            raise StorageError(f"file exceeds {MAX_BYTES} bytes")

        ext = mimetypes.guess_extension(content_type) or ".bin"
        rel = f"{tenant_id}/{room_id}/{uuid4().hex}{ext}"
        dest = self._base / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        return f"{self._public_base()}{self._url_prefix}/{rel}"

    async def save_document(
        self,
        tenant_id: UUID,
        document_id: UUID,
        filename: str,
        content: bytes,
        content_type: str,
    ) -> SavedDocument:
        if content_type not in ALLOWED_DOC_MIME:
            raise StorageError(f"content type '{content_type}' not allowed for documents")
        if len(content) > MAX_DOC_BYTES:
            raise StorageError(f"file exceeds {MAX_DOC_BYTES} bytes")

        ext = mimetypes.guess_extension(content_type) or Path(filename).suffix or ".bin"
        rel = f"{tenant_id}/documents/{document_id.hex}{ext}"
        dest = self._base / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        return SavedDocument(
            public_url=f"{self._public_base()}{self._url_prefix}/{rel}",
            local_path=str(dest),
        )


def get_storage() -> Storage:
    # R2 backend goes here in Phase 10.
    return LocalStorage()
