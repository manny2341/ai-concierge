"""Document upload + listing.

Upload flow (dev mode):
  1. POST /properties/{id}/documents with multipart file.
  2. Endpoint persists the file via LocalStorage, inserts a documents row with
     status='pending', enqueues embed_document via Celery, returns the row.
  3. Worker picks up the task, parses + chunks + embeds, flips status='ready'.
  4. Frontend polls GET /documents/{id} until status == 'ready'.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, require_role, require_tenant
from app.db.models import Document, Property
from app.schemas.document import DocumentRead
from app.services.audit import write_audit
from app.services.storage import ALLOWED_DOC_MIME, MAX_DOC_BYTES, StorageError, get_storage

property_docs_router = APIRouter(prefix="/properties/{property_id}/documents", tags=["documents"])
doc_router = APIRouter(prefix="/documents", tags=["documents"])

WRITE_ROLES = ("owner", "manager")


def _to_read(doc: Document) -> DocumentRead:
    storage = get_storage()
    return DocumentRead(
        id=doc.id,
        tenant_id=doc.tenant_id,
        property_id=doc.property_id,
        title=doc.title,
        source_url=storage.read_url(doc.source_url),
        mime_type=doc.mime_type,
        byte_size=doc.byte_size,
        status=doc.status,
        metadata=doc.metadata_,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


async def _ensure_property(db: AsyncSession, property_id: UUID) -> None:
    exists = (
        await db.execute(
            select(Property.id).where(Property.id == property_id, Property.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if exists is None:
        raise HTTPException(status_code=404, detail="property not found")


@property_docs_router.post(
    "",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    property_id: UUID,
    file: UploadFile = File(...),
    ctx: TenantContext = Depends(require_role(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> DocumentRead:
    await _ensure_property(db, property_id)

    if not file.content_type or file.content_type not in ALLOWED_DOC_MIME:
        raise HTTPException(status_code=415, detail=f"unsupported media type: {file.content_type}")

    content = await file.read()
    if len(content) > MAX_DOC_BYTES:
        raise HTTPException(status_code=413, detail="file exceeds max size")

    doc_id = uuid4()
    storage = get_storage()
    try:
        saved = await storage.save_document(
            tenant_id=ctx.tenant_id,
            document_id=doc_id,
            filename=file.filename or "document",
            content=content,
            content_type=file.content_type,
        )
    except StorageError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    doc = Document(
        id=doc_id,
        tenant_id=ctx.tenant_id,
        property_id=property_id,
        title=file.filename or "Untitled document",
        source_url=saved.public_url,
        mime_type=file.content_type,
        byte_size=len(content),
        status="pending",
        uploaded_by=ctx.user.id,
        metadata_={"filename": file.filename},
    )
    db.add(doc)
    await db.flush()

    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="document.upload",
        entity_type="document",
        entity_id=doc.id,
        diff={"filename": file.filename, "bytes": len(content), "mime": file.content_type},
    )
    await db.commit()

    # Enqueue ingestion. Celery worker picks it up and updates status → ready.
    from app.tasks.embed_document import embed_document

    embed_document.delay(str(doc.id), str(ctx.tenant_id))

    return _to_read(doc)


@property_docs_router.get("", response_model=list[DocumentRead])
async def list_documents_for_property(
    property_id: UUID,
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> list[DocumentRead]:
    await _ensure_property(db, property_id)
    rows = (
        (
            await db.execute(
                select(Document)
                .where(
                    Document.property_id == property_id,
                    Document.deleted_at.is_(None),
                )
                .order_by(Document.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [_to_read(d) for d in rows]


@doc_router.get("/{document_id}", response_model=DocumentRead)
async def get_document(
    document_id: UUID,
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> DocumentRead:
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    return _to_read(doc)


@doc_router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: UUID,
    ctx: TenantContext = Depends(require_role(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> None:
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    doc.deleted_at = datetime.now(tz=UTC)
    await db.flush()
    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="document.delete",
        entity_type="document",
        entity_id=doc.id,
    )
    await db.commit()
