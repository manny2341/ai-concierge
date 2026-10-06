"""Dashboard conversation viewer — authenticated, tenant-scoped."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, require_tenant
from app.db.models import Conversation, Message
from app.schemas.chat import ConversationDetail, ConversationRead, MessageRead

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
        .order_by(Conversation.started_at.desc())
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
