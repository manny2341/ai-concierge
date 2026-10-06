"""Storage provider abstraction.

Two implementations:
  - LocalStorage (default): files on disk under UPLOAD_ROOT, served by a static
    mount. Development only.
  - R2Storage: Cloudflare R2 over the S3 API. Selected when R2_ENDPOINT,
    R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY and R2_PUBLIC_BASE are all set.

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
    """True when every R2 setting needed to both write and serve objects is set.

    R2_PUBLIC_BASE is included deliberately: without it we can upload but cannot
    produce a URL anyone can fetch, which would silently store unreachable
    references. Better to stay on local storage than to half-enable R2.
    """
    s = get_settings()
    return bool(
        s.r2_endpoint and s.r2_access_key_id and s.r2_secret_access_key and s.r2_public_base
    )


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
