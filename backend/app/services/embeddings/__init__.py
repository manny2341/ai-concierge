"""Embedding provider abstraction.

Two implementations:
  - FakeEmbedder: deterministic hash-based bag-of-words. No external calls.
    Similar texts share vocabulary → close cosine similarity → usable for RAG demo.
  - OpenAIEmbedder: real embeddings via OpenAI. Enabled when OPENAI_API_KEY is set.
"""

from __future__ import annotations

from app.config import get_settings
from app.services.embeddings.base import EmbeddingProvider
from app.services.embeddings.fake import FakeEmbedder

_provider: EmbeddingProvider | None = None


def get_embedder() -> EmbeddingProvider:
    """Return the process-wide embedder. Cached across calls."""
    global _provider
    if _provider is not None:
        return _provider

    settings = get_settings()
    if settings.openai_api_key and settings.embedding_model.startswith("text-embedding"):
        from app.services.embeddings.openai_embedder import OpenAIEmbedder

        _provider = OpenAIEmbedder(
            api_key=settings.openai_api_key,
            model=settings.embedding_model,
            dim=settings.embedding_dim,
        )
    else:
        _provider = FakeEmbedder(dim=settings.embedding_dim)
    return _provider


__all__ = ["EmbeddingProvider", "FakeEmbedder", "get_embedder"]
