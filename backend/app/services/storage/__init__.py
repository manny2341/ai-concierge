"""Storage provider abstraction.

Two implementations:
  - LocalStorage (default): files on disk under UPLOAD_ROOT, served by a static
    mount. Development only.
  - R2Storage: private Cloudflare R2 over the S3 API. Selected when the R2
    endpoint, bucket and scoped credentials are set.

Selection mirrors the LLM, embedding and email providers: configuration decides,
and callers only see the Storage protocol.
"""

from __future__ import annotations

from app.config import get_settings
from app.services.storage.base import (
    ALLOWED_DOC_MIME,
    ALLOWED_MIME,
    MAX_BYTES,
    MAX_DOC_BYTES,
    DocumentNotFoundError,
    SavedDocument,
    Storage,
    StorageError,
    validate_document,
    validate_image,
)
from app.services.storage.local import UPLOAD_URL_PREFIX, LocalStorage, upload_root

_provider: Storage | None = None


def r2_configured() -> bool:
    """True when private R2 storage and presigned reads are available."""
    s = get_settings()
    return bool(s.r2_endpoint and s.r2_access_key_id and s.r2_secret_access_key and s.r2_bucket)


def get_storage() -> Storage:
    """Return the process-wide storage backend. Cached across calls."""
    global _provider
    if _provider is not None:
        return _provider

    if r2_configured():
        from app.services.storage.r2 import R2Storage

        settings = get_settings()
        _provider = R2Storage(
            bucket=settings.r2_bucket,
            public_base=settings.r2_public_base,
            signed_url_ttl_seconds=settings.r2_signed_url_ttl_seconds,
        )
    else:
        _provider = LocalStorage()
    return _provider


def reset_storage() -> None:
    """Drop the cached backend. For tests that switch configuration."""
    global _provider
    _provider = None


__all__ = [
    "ALLOWED_DOC_MIME",
    "ALLOWED_MIME",
    "MAX_BYTES",
    "MAX_DOC_BYTES",
    "UPLOAD_URL_PREFIX",
    "DocumentNotFoundError",
    "LocalStorage",
    "SavedDocument",
    "Storage",
    "StorageError",
    "get_storage",
    "r2_configured",
    "reset_storage",
    "upload_root",
    "validate_document",
    "validate_image",
]
