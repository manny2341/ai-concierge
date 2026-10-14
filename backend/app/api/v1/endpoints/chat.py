"""Public chat endpoints. No user auth — a session token identifies the guest.

  POST /chat/session      body: {tenant_slug} → {session_id, session_token}
  GET  /chat/catalog/{tenant_slug} → public available-room catalogue
  POST /chat/{sid}/message body: {content}, header X-Chat-Session-Token
     → text/event-stream of {"type": ..., ...} events.

The endpoint is rate-limited by IP + token in Phase 10; MVP relies on the
tenant-side rate limiter on the widget host.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select, text

from app.db.models import Facility, Property, Room, RoomFacility, Tenant
from app.db.session import AsyncSessionLocal
from app.schemas.chat import ChatSessionCreate, ChatSessionResponse, MessageIn
from app.schemas.public_catalog import PublicRoomCatalogRead, PublicRoomRead
from app.services import chat as chat_service
from app.services.storage import get_storage
from app.services.usage import (
    LLMBudgetExceededError,
    LLMDisabledError,
    assert_can_call_llm,
)

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/catalog/{tenant_slug}", response_model=PublicRoomCatalogRead)
async def get_public_room_catalog(tenant_slug: str) -> PublicRoomCatalogRead:
    """Return the available rooms a guest may safely browse without signing in."""
    async with AsyncSessionLocal() as session:
        tenant = (
            (
                await session.execute(
                    select(Tenant.id, Tenant.slug, Tenant.name).where(
                        Tenant.slug == tenant_slug,
                        Tenant.deleted_at.is_(None),
                    )
                )
            )
            .mappings()
            .one_or_none()
        )
        if tenant is None:
            raise HTTPException(status_code=404, detail="tenant not found")

        await session.execute(
            text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
            {"setting_value": str(tenant["id"])},
        )
        room_rows = (
            await session.execute(
                select(Room, Property)
                .join(Property, Property.id == Room.property_id)
                .where(
                    Room.is_available.is_(True),
                    Room.deleted_at.is_(None),
                    Property.deleted_at.is_(None),
                )
                .order_by(Property.name, Room.price_amount, Room.name)
            )
        ).all()

        room_ids = [room.id for room, _property in room_rows]
        labels_by_room: dict[UUID, list[str]] = {room_id: [] for room_id in room_ids}
        if room_ids:
            facility_rows = (
                await session.execute(
                    select(RoomFacility.room_id, Facility.label)
                    .join(Facility, Facility.id == RoomFacility.facility_id)
                    .where(RoomFacility.room_id.in_(room_ids))
                    .order_by(Facility.label)
                )
            ).all()
            for room_id, label in facility_rows:
                labels_by_room[room_id].append(label)

    storage = get_storage()
    rooms = [
        PublicRoomRead(
            id=room.id,
            property_id=property_.id,
            property_name=property_.name,
            property_city=property_.city,
            property_postcode=property_.postcode,
            property_description=property_.description,
            property_hero_image_url=(
                storage.read_url(property_.hero_image_url) if property_.hero_image_url else None
            ),
            name=room.name,
            room_type=room.room_type,
            price_amount=room.price_amount,
            price_currency=room.price_currency,
            price_period=room.price_period,
            available_from=room.available_from,
            available_until=room.available_until,
            size_sqm=room.size_sqm,
            floor=room.floor,
            description=room.description,
            images=[storage.read_url(url) for url in (room.images or [])],
            facility_labels=labels_by_room[room.id],
        )
        for room, property_ in room_rows
    ]
    return PublicRoomCatalogRead(
        tenant_slug=str(tenant["slug"]),
        tenant_name=str(tenant["name"]),
        rooms=rooms,
    )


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
