"""Retrieval side of the RAG pipeline.

Given a natural-language query, embed it and pull the top-k most similar
chunks from ``document_chunks`` for the current tenant, optionally scoped
to a specific property.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.embeddings import get_embedder


@dataclass
class RetrievedChunk:
    chunk_id: UUID
    document_id: UUID
    document_title: str
    property_id: UUID | None
    chunk_index: int
    content: str
    score: float  # 0..1, higher = more similar (1 - cosine distance)


async def search(
    db: AsyncSession,
    *,
    query: str,
    limit: int = 5,
    property_id: UUID | None = None,
) -> list[RetrievedChunk]:
    """Return the top-`limit` chunks most similar to `query`.

    The session is expected to already be scoped to the caller's tenant
    (SET LOCAL app.current_tenant_id), so RLS handles isolation for us.
    """
    embedder = get_embedder()
    (vec,) = await embedder.embed([query])

    # pgvector's `<=>` = cosine distance (0 = identical). We convert to a
    # similarity score (1 = identical) so scores read intuitively.
    sql = text(
        """
        SELECT
            c.id                                  AS chunk_id,
            c.document_id                         AS document_id,
            d.title                               AS document_title,
            d.property_id                         AS property_id,
            c.chunk_index                         AS chunk_index,
            c.content                             AS content,
            1.0 - (c.embedding <=> :qvec)         AS score
        FROM document_chunks c
        JOIN documents d ON d.id = c.document_id
        WHERE d.deleted_at IS NULL
          AND (
              CAST(:pid AS uuid) IS NULL
              OR d.property_id = CAST(:pid AS uuid)
              OR d.property_id IS NULL
          )
        ORDER BY c.embedding <=> :qvec
        LIMIT :limit
        """
    ).bindparams(
        bindparam("qvec", type_=Vector(len(vec))),
        bindparam("pid"),
        bindparam("limit"),
    )
    rows = (
        await db.execute(sql, {"qvec": vec, "pid": property_id, "limit": limit})
    ).mappings().all()

    return [
        RetrievedChunk(
            chunk_id=r["chunk_id"],
            document_id=r["document_id"],
            document_title=r["document_title"],
            property_id=r["property_id"],
            chunk_index=r["chunk_index"],
            content=r["content"],
            score=float(r["score"]),
        )
        for r in rows
    ]
