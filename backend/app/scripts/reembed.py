"""Re-embed stored documents.

Needed whenever the embedding provider changes. FakeEmbedder's hash-based
vectors and OpenAI's are both 1536-dimensional, so nothing in the schema
objects — but they are not comparable. Mixing them in one index means
retrieval silently returns nonsense for the older rows. Switching
OPENAI_API_KEY on therefore requires re-embedding everything that was
ingested before the switch.

The task replaces a document's chunks rather than appending, so this is
idempotent and safe to re-run.

Usage (from repo root):
    # everything
    docker compose exec backend python -m app.scripts.reembed

    # one tenant
    docker compose exec backend python -m app.scripts.reembed --tenant <uuid>

    # see what would happen
    docker compose exec backend python -m app.scripts.reembed --dry-run
"""

from __future__ import annotations

import argparse
import asyncio
from uuid import UUID

from sqlalchemy import text

from app.db.session import AsyncSessionLocal
from app.logging_config import configure_logging, get_logger
from app.services.embeddings import get_embedder
from app.tasks.embed_document import _embed_document_async

log = get_logger("reembed")


async def _documents(tenant_id: UUID | None) -> list[tuple[str, str]]:
    """Every document as (id, tenant_id), read with RLS bypassed per tenant.

    Documents are read tenant by tenant because RLS scopes every query to one
    tenant at a time; there is no cross-tenant read for the app role.
    """
    async with AsyncSessionLocal() as session:
        if tenant_id is not None:
            tenant_ids = [str(tenant_id)]
        else:
            # tenants is not itself tenant-scoped, so this listing is allowed.
            rows = (await session.execute(text("SELECT id FROM tenants ORDER BY created_at"))).all()
            tenant_ids = [str(r[0]) for r in rows]

        out: list[tuple[str, str]] = []
        for tid in tenant_ids:
            await session.execute(
                text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
                {"setting_value": tid},
            )
            docs = (
                await session.execute(
                    text("SELECT id FROM documents WHERE tenant_id = :t ORDER BY created_at"),
                    {"t": tid},
                )
            ).all()
            out.extend((str(d[0]), tid) for d in docs)
        return out


async def main(tenant_id: UUID | None, dry_run: bool) -> None:
    configure_logging()
    embedder = get_embedder()
    docs = await _documents(tenant_id)

    log.info(
        "reembed.start",
        embedder=embedder.name,
        documents=len(docs),
        tenant=str(tenant_id) if tenant_id else "all",
        dry_run=dry_run,
    )

    if embedder.name.startswith("fake") and not dry_run:
        log.warning(
            "reembed.fake_embedder",
            detail="running against the fake embedder — set OPENAI_API_KEY first "
            "or this will simply rewrite the same unusable vectors",
        )

    if dry_run:
        for doc_id, tid in docs:
            log.info("reembed.would_process", document_id=doc_id, tenant_id=tid)
        return

    ok = failed = 0
    for doc_id, tid in docs:
        try:
            await _embed_document_async(doc_id, tid)
            ok += 1
        except Exception as e:  # keep going; one bad document must not stop the run
            failed += 1
            log.error("reembed.failed", document_id=doc_id, error=str(e))

    log.info("reembed.done", succeeded=ok, failed=failed)


def _cli() -> None:
    ap = argparse.ArgumentParser(description="Re-embed stored documents.")
    ap.add_argument("--tenant", type=UUID, default=None, help="limit to one tenant id")
    ap.add_argument("--dry-run", action="store_true", help="list documents without re-embedding")
    args = ap.parse_args()
    asyncio.run(main(args.tenant, args.dry_run))


if __name__ == "__main__":
    _cli()
