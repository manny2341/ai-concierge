"""Deterministic hash-based bag-of-words embedder.

Strategy: tokenize on word boundaries, hash each token into a small set of
dimensions with a signed weight, sum, normalise to a unit vector.

Properties (enough for a working RAG demo without external API calls):
  * deterministic — same text → same vector
  * shape matches the real embedder's `vector(1536)` column, so nothing else changes
  * similar texts share tokens → high cosine similarity
  * fast (~10 µs per short text)
"""

from __future__ import annotations

import hashlib
import math
import re

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class FakeEmbedder:
    dim: int
    name: str = "fake-hash-bow"

    def __init__(self, dim: int = 1536, hashes_per_token: int = 3) -> None:
        self.dim = dim
        self._k = hashes_per_token

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = _TOKEN_RE.findall(text.lower())
        if not tokens:
            # Non-zero seed so zero-length inputs still produce a valid unit vector.
            vec[0] = 1.0
            return vec

        for tok in tokens:
            # Each token contributes to `k` dimensions with signed weight so the
            # accumulated vector doesn't just count magnitudes — it discriminates.
            for salt in range(self._k):
                h = hashlib.blake2s(f"{salt}\x00{tok}".encode(), digest_size=8).digest()
                idx = int.from_bytes(h[:4], "big") % self.dim
                sign = 1.0 if (h[4] & 1) else -1.0
                vec[idx] += sign

        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]
