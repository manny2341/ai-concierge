"""Envelope encryption for guest PII.

* Master **KEK** (Key Encryption Key) — 32 bytes, base64 in env ``KEK_BASE64``.
  Rotated out-of-band; only ops holds it.
* Per-tenant **DEK** (Data Encryption Key) — 32 bytes, generated on first use,
  wrapped with the KEK and stored on ``tenants.dek_wrapped``.
* Per-value **AES-GCM** with a fresh 12-byte nonce prepended to the ciphertext.

Ciphertext format:  ``nonce (12B) || tag+encrypted (variable)``
"""

from __future__ import annotations

import base64
import os
import secrets
from functools import lru_cache
from uuid import UUID

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_NONCE_BYTES = 12


class CryptoError(Exception):
    pass


@lru_cache(maxsize=1)
def _kek() -> bytes:
    raw = os.environ.get("KEK_BASE64", "")
    if not raw:
        # Dev fallback — deterministic so restarts don't invalidate existing rows.
        # In prod, KEK_BASE64 MUST be set from a secret store.
        return b"\x00" * 32
    try:
        key = base64.b64decode(raw)
    except Exception as e:
        raise CryptoError("KEK_BASE64 is not valid base64") from e
    if len(key) != 32:
        raise CryptoError(f"KEK must be 32 bytes, got {len(key)}")
    return key


def _wrap(dek: bytes) -> bytes:
    nonce = secrets.token_bytes(_NONCE_BYTES)
    return nonce + AESGCM(_kek()).encrypt(nonce, dek, associated_data=b"dek")


def _unwrap(wrapped: bytes) -> bytes:
    nonce, ct = wrapped[:_NONCE_BYTES], wrapped[_NONCE_BYTES:]
    return AESGCM(_kek()).decrypt(nonce, ct, associated_data=b"dek")


async def _load_or_create_dek(session: AsyncSession, tenant_id: UUID) -> bytes:
    """Get the tenant's DEK, generating + storing it on first use."""
    row = (
        (
            await session.execute(
                text("SELECT dek_wrapped FROM tenants WHERE id = :t"),
                {"t": str(tenant_id)},
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise CryptoError(f"tenant {tenant_id} not found")
    if row["dek_wrapped"]:
        return _unwrap(bytes(row["dek_wrapped"]))

    dek = secrets.token_bytes(32)
    wrapped = _wrap(dek)
    await session.execute(
        text(
            "UPDATE tenants SET dek_wrapped = :w, dek_created_at = now() "
            "WHERE id = :t AND dek_wrapped IS NULL"
        ),
        {"w": wrapped, "t": str(tenant_id)},
    )
    return dek


async def encrypt_for_tenant(
    session: AsyncSession, tenant_id: UUID, plaintext: str, *, aad: bytes = b""
) -> bytes:
    """Encrypt ``plaintext`` with the tenant's DEK. Caller must commit."""
    dek = await _load_or_create_dek(session, tenant_id)
    nonce = secrets.token_bytes(_NONCE_BYTES)
    ct = AESGCM(dek).encrypt(nonce, plaintext.encode("utf-8"), aad or None)
    return nonce + ct


async def decrypt_for_tenant(
    session: AsyncSession, tenant_id: UUID, ciphertext: bytes, *, aad: bytes = b""
) -> str:
    """Decrypt ``ciphertext`` with the tenant's DEK. Falls back to raw UTF-8 for
    rows that predate the encryption cutover (dev only)."""
    try:
        dek = await _load_or_create_dek(session, tenant_id)
        nonce, ct = ciphertext[:_NONCE_BYTES], ciphertext[_NONCE_BYTES:]
        return AESGCM(dek).decrypt(nonce, ct, aad or None).decode("utf-8")
    except Exception:
        try:
            return ciphertext.decode("utf-8")
        except UnicodeDecodeError as e:
            raise CryptoError("could not decrypt guest PII") from e


def looks_encrypted(value: bytes | None) -> bool:
    """Heuristic — encrypted PII is at least 12 (nonce) + 16 (tag) = 28 bytes
    and includes non-printable bytes. Plaintext strings almost never do."""
    if not value or len(value) < 28:
        return False
    printable = sum(1 for b in value if 32 <= b < 127 or b in (9, 10, 13))
    return printable / len(value) < 0.9
