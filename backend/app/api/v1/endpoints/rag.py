"""RAG search endpoint — the retrieval half of the pipeline.

Given a query, returns the top-k most-similar chunks for the caller's tenant,
optionally scoped to a single property.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, require_tenant
from app.schemas.document import DocumentChunkRead
from app.services.rag import search

router = APIRouter(prefix="/rag", tags=["rag"])


@router.get("/search", response_model=list[DocumentChunkRead])
async def rag_search(
    q: str = Query(..., min_length=1, max_length=500),
    limit: int = Query(5, ge=1, le=25),
    property_id: UUID | None = None,
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> list[DocumentChunkRead]:
    hits = await search(db, query=q, limit=limit, property_id=property_id)
    return [
        DocumentChunkRead(
            chunk_id=h.chunk_id,
            document_id=h.document_id,
            document_title=h.document_title,
            property_id=h.property_id,
            chunk_index=h.chunk_index,
            content=h.content,
            score=h.score,
        )
        for h in hits
    ]
