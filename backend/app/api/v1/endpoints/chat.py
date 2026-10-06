"""Public chat endpoints. No user auth — a session token identifies the guest.

  POST /chat/session      body: {tenant_slug} → {session_id, session_token}
  POST /chat/{sid}/message body: {content}, header X-Chat-Session-Token
     → text/event-stream of {"type": ..., ...} events.

The endpoint is rate-limited by IP + token in Phase 10; MVP relies on the
tenant-side rate limiter on the widget host.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Header, HTTPException, status
from fastapi.responses import StreamingResponse

from app.schemas.chat import ChatSessionCreate, ChatSessionResponse, MessageIn
from app.services import chat as chat_service
from app.services.usage import (
    LLMBudgetExceededError,
    LLMDisabledError,
    assert_can_call_llm,
)

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/session", response_model=ChatSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(body: ChatSessionCreate) -> ChatSessionResponse:
    try:
        conv_id, token = await chat_service.create_conversation(
            tenant_slug=body.tenant_slug, channel=body.channel or "web"
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    from sqlalchemy import text  # local import — small dependency, not worth global

    from app.db.session import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        row = (
            (
                await session.execute(
                    text("SELECT name FROM tenants WHERE slug = :s"),
                    {"s": body.tenant_slug},
                )
            )
            .mappings()
            .one()
        )
    return ChatSessionResponse(session_id=conv_id, session_token=token, tenant_name=row["name"])


@router.post("/{session_id}/message")
async def send_message(
    session_id: str,
    body: MessageIn,
    x_chat_session_token: str | None = Header(default=None, alias="X-Chat-Session-Token"),
) -> StreamingResponse:
    if not x_chat_session_token:
        raise HTTPException(status_code=401, detail="missing X-Chat-Session-Token")

    resolved = await chat_service.resolve_session(x_chat_session_token)
    if resolved is None:
        raise HTTPException(status_code=404, detail="session not found")
    conv_id, tenant_id = resolved
    if str(conv_id) != session_id:
        raise HTTPException(status_code=403, detail="token does not match session")

    # Check the spend controls before the response starts. Once StreamingResponse
    # has sent its headers a raise can only truncate the stream, so the caller
    # would never see a usable status.
    try:
        await assert_can_call_llm(tenant_id)
    except LLMBudgetExceededError as e:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="This workspace has reached its monthly AI usage limit.",
        ) from e
    except LLMDisabledError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The assistant is temporarily unavailable.",
        ) from e

    async def event_stream() -> AsyncIterator[bytes]:
        try:
            async for event in chat_service.handle_user_turn(
                conversation_id=conv_id, tenant_id=tenant_id, user_content=body.content
            ):
                payload = json.dumps(event)
                yield f"data: {payload}\n\n".encode()
        except (LLMBudgetExceededError, LLMDisabledError):
            # The cap was crossed between the check above and the call, or by a
            # concurrent turn. Headers are already out, so report it in-band.
            payload = json.dumps(
                {"type": "error", "error": "usage_limit", "message": "AI usage limit reached."}
            )
            yield f"data: {payload}\n\n".encode()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )
