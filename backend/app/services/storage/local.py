"""Local-filesystem storage for development.

Files land under the ``UPLOAD_ROOT`` setting (``/app/uploads`` in the container)
and are served by a FastAPI static mount. Fine for a laptop; unsuitable for
production, where the API and worker do not share a disk and Railway's
filesystem is wiped on every redeploy.
"""

from __future__ import annotations

import mimetypes
from pathlib import Path
from uuid import UUID, uuid4

from app.config import get_settings
from app.services.storage.base import (
    DocumentNotFoundError,
    SavedDocument,
    validate_document,
    validate_image,
)

UPLOAD_URL_PREFIX = "/uploads"


def upload_root() -> Path:
    """Filesystem root for dev uploads, from settings so it can be relocated."""
    return Path(get_settings().upload_root)


class LocalStorage:
    name = "local"

    def __init__(self, base_dir: Path | None = None, url_prefix: str = UPLOAD_URL_PREFIX) -> None:
        self._base = base_dir if base_dir is not None else upload_root()
        self._url_prefix = url_prefix
        self._base.mkdir(parents=True, exist_ok=True)

    def _public_base(self) -> str:
        settings = get_settings()
        return getattr(settings, "public_api_base", "") or "http://localhost:8080"

    def _write(self, rel: str, content: bytes) -> Path:
        dest = self._base / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        return dest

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
        rel = f"{tenant_id}/{room_id}/{uuid4().hex}{ext}"
        self._write(rel, content)
        return f"{self._public_base()}{self._url_prefix}/{rel}"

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
        rel = f"{tenant_id}/documents/{document_id.hex}{ext}"
        dest = self._write(rel, content)
        return SavedDocument(
            public_url=f"{self._public_base()}{self._url_prefix}/{rel}",
            local_path=str(dest),
        )

    async def read_document(self, source_url: str) -> bytes:
        """Resolve one of our own ``/uploads/`` URLs back to bytes on disk.

        This logic used to live in the Celery task with its own hardcoded root,
        which drifted out of sync with the setting. It belongs here.
        """
        prefix = f"{self._url_prefix}/"
        if prefix in source_url:
            rel = source_url.split(prefix, 1)[1]
            path = self._base / rel
        else:
            # Pre-existing rows (and the seed script) may hold a bare path.
            path = Path(source_url)
        if not path.is_file():
            raise DocumentNotFoundError(f"no file at {path}")
        return path.read_bytes()

    def read_url(self, source_url: str) -> str:
        return source_url

    def normalize_reference(self, source_url: str) -> str:
        return source_url
