"""Dashboard conversation viewer — authenticated, tenant-scoped."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, require_role, require_tenant
from app.db.models import Conversation, Guest, Message
from app.schemas.chat import (
    ConversationDetail,
    ConversationRead,
    ConversationStatusRead,
    ConversationStatusUpdate,
    MessageRead,
)
from app.services.audit import write_audit
from app.services.crypto import decrypt_for_tenant

router = APIRouter(prefix="/conversations", tags=["conversations"])


def _to_read(conv: Conversation, message_count: int) -> ConversationRead:
    return ConversationRead(
        id=conv.id,
        tenant_id=conv.tenant_id,
        channel=conv.channel,
        status=conv.status,
        started_at=conv.started_at,
        ended_at=conv.ended_at,
        preferences=conv.preferences or {},
        summary=conv.summary,
        message_count=message_count,
    )


@router.get("", response_model=list[ConversationRead])
async def list_conversations(
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
    limit: int = Query(50, ge=1, le=200),
) -> list[ConversationRead]:
    stmt = (
        select(Conversation, func.count(Message.id).label("message_count"))
        .outerjoin(Message, Message.conversation_id == Conversation.id)
        .group_by(Conversation.id)
        .order_by(
            case((Conversation.status == "needs_attention", 0), else_=1),
            Conversation.started_at.desc(),
        )
        .limit(limit)
    )
    rows = (await db.execute(stmt)).all()
    return [_to_read(c, int(mc or 0)) for c, mc in rows]


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: UUID,
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> ConversationDetail:
    conv = (
        await db.execute(select(Conversation).where(Conversation.id == conversation_id))
    ).scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=404, detail="conversation not found")

    msgs = (
        (
            await db.execute(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.created_at)
            )
        )
        .scalars()
        .all()
    )

    guest_email = None
    guest_name = None
    guest_phone = None
    if conv.guest_id:
        guest = (
            await db.execute(select(Guest).where(Guest.id == conv.guest_id))
        ).scalar_one_or_none()
        if guest is not None:
            guest_name = guest.name
            if guest.email_encrypted:
                guest_email = await decrypt_for_tenant(
                    db,
                    ctx.tenant_id,
                    bytes(guest.email_encrypted),
                    aad=b"guest.email",
                )
            if guest.phone_encrypted:
                guest_phone = await decrypt_for_tenant(
                    db,
                    ctx.tenant_id,
                    bytes(guest.phone_encrypted),
                    aad=b"guest.phone",
                )

    return ConversationDetail(
        id=conv.id,
        tenant_id=conv.tenant_id,
        channel=conv.channel,
        status=conv.status,
        started_at=conv.started_at,
        ended_at=conv.ended_at,
        preferences=conv.preferences or {},
        summary=conv.summary,
        message_count=len(msgs),
        guest_email=guest_email,
        guest_name=guest_name,
        guest_phone=guest_phone,
        messages=[
            MessageRead(
                id=m.id,
                role=m.role,
                content=m.content,
                model=m.model,
                created_at=m.created_at,
                retrieved_chunks=list(m.retrieved_chunks or []),
            )
            for m in msgs
        ],
    )


@router.patch("/{conversation_id}", response_model=ConversationStatusRead)
async def update_conversation_status(
    conversation_id: UUID,
    body: ConversationStatusUpdate,
    ctx: TenantContext = Depends(require_role("owner", "manager")),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> ConversationStatusRead:
    conv = (
        await db.execute(select(Conversation).where(Conversation.id == conversation_id))
    ).scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=404, detail="conversation not found")

    previous = conv.status
    conv.status = body.status
    conv.ended_at = datetime.now(tz=UTC) if body.status == "resolved" else None
    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action=f"conversation.{body.status}",
        entity_type="conversation",
        entity_id=conversation_id,
        diff={"status": {"from": previous, "to": body.status}},
    )
    await db.commit()
    return ConversationStatusRead(id=conv.id, status=conv.status, ended_at=conv.ended_at)
