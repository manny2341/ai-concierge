"""Password hashing. Argon2id via the low-level hashlib is overkill for MVP,
so we use passlib-style hashing built on hashlib.scrypt (stdlib, no extra deps).

Format: `scrypt$<n>$<r>$<p>$<salt_hex>$<hash_hex>`
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets

_N = 2**14  # CPU/memory cost
_R = 8
_P = 1
_DKLEN = 64


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, dklen=_DKLEN
    )
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${derived.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        prefix, n_s, r_s, p_s, salt_hex, hash_hex = stored.split("$")
    except ValueError:
        return False
    if prefix != "scrypt":
        return False
    try:
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n_s),
            r=int(r_s),
            p=int(p_s),
            dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(derived, expected)
