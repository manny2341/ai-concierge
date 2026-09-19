"""OpenAI embeddings — enabled when OPENAI_API_KEY is set.

Kept as a thin wrapper so the RAG pipeline is provider-agnostic. Uses batch
requests (up to 100 inputs per call, per OpenAI limits).
"""

from __future__ import annotations

from typing import cast

from openai import AsyncOpenAI


class OpenAIEmbedder:
    name: str = "openai"

    def __init__(self, *, api_key: str, model: str, dim: int) -> None:
        self._client = AsyncOpenAI(api_key=api_key)
        self._model = model
        self.dim = dim
        self.name = f"openai:{model}"

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        batch = 100
        out: list[list[float]] = []
        for i in range(0, len(texts), batch):
            resp = await self._client.embeddings.create(
                model=self._model,
                input=texts[i : i + batch],
            )
            out.extend(cast(list[float], item.embedding) for item in resp.data)
        return out
