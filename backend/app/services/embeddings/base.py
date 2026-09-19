from __future__ import annotations

from typing import Protocol


class EmbeddingProvider(Protocol):
    """Any embedder returns fixed-length unit vectors so cosine similarity works."""

    dim: int
    name: str

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts. Same length as input."""
        ...
