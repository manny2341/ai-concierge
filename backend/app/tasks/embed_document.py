"""Celery task: parse an uploaded document, chunk it, embed the chunks,
insert them into ``document_chunks``, flip the document to ``ready``.

Runs synchronously inside the Celery worker. Uses ``asyncio.run`` to hop
into async SQLAlchemy since the rest of the app is async.

The worker connects as ``concierge_app`` (RLS-enforced), so the task takes
``tenant_id`` explicitly and sets ``app.current_tenant_id`` at the start of
every transaction it opens.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.logging_config import configure_logging, get_logger
from app.services.chunker import approx_token_count, chunk_text
from app.services.embeddings import get_embedder
from app.services.parsers import ParserError, parse
from app.services.storage import DocumentNotFoundError, StorageError, get_storage
from app.worker import celery_app


async def _set_tenant(session: AsyncSession, tenant_id: str) -> None:
    await session.execute(
        text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
        {"setting_value": str(tenant_id)},
    )


async def _fetch_document(session: AsyncSession, document_id: UUID) -> dict[str, Any] | None:
    row = (
        (
            await session.execute(
                text(
                    "SELECT id, tenant_id, property_id, title, source_url, mime_type "
                    "FROM documents WHERE id = :id"
                ),
                {"id": str(document_id)},
            )
        )
        .mappings()
        .one_or_none()
    )
    return dict(row) if row is not None else None


async def _update_status(
    session: AsyncSession,
    document_id: UUID,
    status: str,
    metadata_extra: dict[str, Any] | None = None,
) -> None:
    if metadata_extra:
        await session.execute(
            text(
                "UPDATE documents SET status = :s, "
                "metadata = metadata || CAST(:extra AS jsonb) "
                "WHERE id = :id"
            ),
            {"s": status, "extra": json.dumps(metadata_extra), "id": str(document_id)},
        )
    else:
        await session.execute(
            text("UPDATE documents SET status = :s WHERE id = :id"),
            {"s": status, "id": str(document_id)},
        )


async def _mark_failed(tenant_id: str, document_id: UUID, error: str) -> None:
    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        await _update_status(session, document_id, "failed", {"error": error})
        await session.commit()


async def _embed_document_async(document_id_str: str, tenant_id: str) -> None:
    log = get_logger("embed_document")
    document_id = UUID(document_id_str)

    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        doc = await _fetch_document(session, document_id)
        if doc is None:
            log.error("embed.doc_not_found", document_id=document_id_str)
            return
        await _update_status(session, document_id, "processing")
        await session.commit()

    # Ask the storage backend for the bytes rather than resolving a path. The
    # worker shares no disk with the API once R2 is enabled, and the task used
    # to keep its own copy of the upload root, which drifted from the setting.
    try:
        data = await get_storage().read_document(doc["source_url"])
    except DocumentNotFoundError as e:
        log.error("embed.document_missing", source_url=doc["source_url"], error=str(e))
        await _mark_failed(tenant_id, document_id, str(e))
        return
    except StorageError as e:
        log.error("embed.storage_error", source_url=doc["source_url"], error=str(e))
        await _mark_failed(tenant_id, document_id, f"storage error: {e}")
        return

    try:
        raw_text = parse(doc["mime_type"], data)
    except ParserError as e:
        log.error("embed.parse_failed", error=str(e))
        await _mark_failed(tenant_id, document_id, str(e))
        return

    chunks = chunk_text(raw_text)
    if not chunks:
        log.warning("embed.no_chunks", document_id=document_id_str)
        async with AsyncSessionLocal() as session:
            await _set_tenant(session, tenant_id)
            await _update_status(session, document_id, "ready", {"chunk_count": 0})
            await session.commit()
        return

    embedder = get_embedder()
    vectors = await embedder.embed(chunks)

    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        # Re-embedding replaces prior chunks so the task is idempotent.
        await session.execute(
            text("DELETE FROM document_chunks WHERE document_id = :id"),
            {"id": str(document_id)},
        )
        for idx, (chunk, vec) in enumerate(zip(chunks, vectors, strict=True)):
            await session.execute(
                text(
                    "INSERT INTO document_chunks "
                    "(id, tenant_id, document_id, chunk_index, content, token_count, "
                    " embedding, metadata) "
                    "VALUES (:id, :tid, :did, :idx, :content, :tokens, :vec, "
                    "        CAST(:meta AS jsonb))"
                ),
                {
                    "id": str(uuid4()),
                    "tid": tenant_id,
                    "did": str(document_id),
                    "idx": idx,
                    "content": chunk,
                    "tokens": approx_token_count(chunk),
                    "vec": str(vec),  # pgvector accepts '[0.1, 0.2, ...]'
                    "meta": json.dumps({"embedder": embedder.name}),
                },
            )
        await _update_status(
            session,
            document_id,
            "ready",
            {"chunk_count": len(chunks), "embedder": embedder.name},
        )
        await session.commit()
        log.info(
            "embed.ready",
            document_id=document_id_str,
            chunks=len(chunks),
            embedder=embedder.name,
        )


@celery_app.task(name="embed_document")  # type: ignore[untyped-decorator]
def embed_document(document_id: str, tenant_id: str) -> None:
    configure_logging()
    asyncio.run(_embed_document_async(document_id, tenant_id))
