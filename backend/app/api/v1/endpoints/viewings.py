"""Viewing endpoints.

Public (via X-Chat-Session-Token):
  POST /chat/{session_id}/viewings  — guest submits a request from the widget.

Authenticated dashboard:
  GET  /viewings                    — list inbox
  PATCH /viewings/{id}              — confirm | decline | ...
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, require_role, require_tenant
from app.db.session import AsyncSessionLocal
from app.schemas.chat import HumanHandoffCreate, HumanHandoffResponse
from app.schemas.viewing import (
    PublicViewingRequestCreate,
    ViewingRead,
    ViewingStatusUpdate,
)
from app.services import chat as chat_service
from app.services import viewings as viewings_service
from app.services.audit import write_audit
from app.services.crypto import decrypt_for_tenant
from app.services.ics import build_viewing_ics

chat_viewings_router = APIRouter(prefix="/chat", tags=["viewings"])
viewings_router = APIRouter(prefix="/viewings", tags=["viewings"])


async def _to_read(row: dict[str, Any], tenant_id: UUID) -> ViewingRead:
    email = ""
    phone = None
    if row.get("email_encrypted"):
        async with AsyncSessionLocal() as s:
            email = await decrypt_for_tenant(
                s,
                tenant_id,
                bytes(row["email_encrypted"]),
                aad=b"guest.email",
            )
    if row.get("phone_encrypted"):
        async with AsyncSessionLocal() as s:
            phone = await decrypt_for_tenant(
                s,
                tenant_id,
                bytes(row["phone_encrypted"]),
                aad=b"guest.phone",
            )
    return ViewingRead(
        id=row["id"],
        room_id=row["room_id"],
        room_name=row["room_name"],
        property_id=row["property_id"],
        property_name=row["property_name"],
        guest_email=email,
        guest_name=row.get("guest_name"),
        guest_phone=phone,
        preferred_datetime=row["preferred_datetime"],
        alternate_datetime=row.get("alternate_datetime"),
        status=row["status"],
        notes=row.get("notes"),
        confirmed_by=row.get("confirmed_by"),
        confirmed_at=row.get("confirmed_at"),
        created_at=row["created_at"],
    )


# ─── Public (chat-session-scoped) ────────────────────────────────────────────


@chat_viewings_router.post(
    "/{session_id}/viewings",
    response_model=ViewingRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_viewing_from_chat(
    session_id: str,
    body: PublicViewingRequestCreate,
    x_chat_session_token: str | None = Header(default=None, alias="X-Chat-Session-Token"),
) -> ViewingRead:
    if not x_chat_session_token:
        raise HTTPException(status_code=401, detail="missing X-Chat-Session-Token")

    resolved = await chat_service.resolve_session(x_chat_session_token)
    if resolved is None:
        raise HTTPException(status_code=404, detail="session not found")
    conv_id, tenant_id = resolved
    if str(conv_id) != session_id:
        raise HTTPException(status_code=403, detail="token does not match session")

    try:
        viewing_id = await viewings_service.create_viewing_request(
            tenant_id=tenant_id,
            room_id=body.room_id,
            guest_email=body.guest_email,
            guest_name=body.guest_name,
            guest_phone=body.guest_phone,
            preferred_datetime=body.preferred_datetime,
            alternate_datetime=body.alternate_datetime,
            notes=body.notes,
            conversation_id=conv_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    # Return the row.
    async with AsyncSessionLocal() as session:
        await session.execute(
            text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
            {"setting_value": str(tenant_id)},
        )
        row = (
            (
                await session.execute(
                    text("""
                    SELECT
                        v.id, v.room_id, v.preferred_datetime, v.alternate_datetime,
                        v.status, v.notes, v.confirmed_by, v.confirmed_at, v.created_at,
                        r.name AS room_name, r.id AS room_id,
                        p.id AS property_id, p.name AS property_name,
                        g.email_encrypted, g.phone_encrypted, g.name AS guest_name
                    FROM viewing_requests v
                    JOIN rooms r ON r.id = v.room_id
                    JOIN properties p ON p.id = r.property_id
                    JOIN guests g ON g.id = v.guest_id
                    WHERE v.id = :id
                    """),
                    {"id": str(viewing_id)},
                )
            )
            .mappings()
            .one()
        )
    return await _to_read(dict(row), tenant_id)


@chat_viewings_router.post(
    "/{session_id}/handoff",
    response_model=HumanHandoffResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def request_human_handoff(
    session_id: str,
    body: HumanHandoffCreate,
    x_chat_session_token: str | None = Header(default=None, alias="X-Chat-Session-Token"),
) -> HumanHandoffResponse:
    if not x_chat_session_token:
        raise HTTPException(status_code=401, detail="missing X-Chat-Session-Token")

    resolved = await chat_service.resolve_session(x_chat_session_token)
    if resolved is None:
        raise HTTPException(status_code=404, detail="session not found")
    conv_id, tenant_id = resolved
    if str(conv_id) != session_id:
        raise HTTPException(status_code=403, detail="token does not match session")

    try:
        created = await viewings_service.create_human_handoff(
            tenant_id=tenant_id,
            conversation_id=conv_id,
            guest_email=str(body.guest_email),
            guest_name=body.guest_name,
            guest_phone=body.guest_phone,
            message=body.message,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return HumanHandoffResponse(
        already_requested=not created,
        message=(
            "Your request is already in the team's inbox."
            if not created
            else "Your request is in the team's inbox. They will reply by email."
        ),
    )


# ─── Dashboard ────────────────────────────────────────────────────────────────


_LIST_SQL = text("""
    SELECT
        v.id, v.room_id, v.preferred_datetime, v.alternate_datetime,
        v.status, v.notes, v.confirmed_by, v.confirmed_at, v.created_at,
        r.name AS room_name,
        p.id AS property_id, p.name AS property_name,
        g.email_encrypted, g.phone_encrypted, g.name AS guest_name
    FROM viewing_requests v
    JOIN rooms r ON r.id = v.room_id
    JOIN properties p ON p.id = r.property_id
    JOIN guests g ON g.id = v.guest_id
    ORDER BY v.preferred_datetime DESC
    """)


@viewings_router.get("", response_model=list[ViewingRead])
async def list_viewings(
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> list[ViewingRead]:
    rows = (await db.execute(_LIST_SQL)).mappings().all()
    return [await _to_read(dict(r), ctx.tenant_id) for r in rows]


@viewings_router.patch("/{viewing_id}", response_model=ViewingRead)
async def update_viewing(
    viewing_id: UUID,
    body: ViewingStatusUpdate,
    ctx: TenantContext = Depends(require_role("owner", "manager")),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> ViewingRead:
    exists = (
        (
            await db.execute(
                text("SELECT id FROM viewing_requests WHERE id = :id"),
                {"id": str(viewing_id)},
            )
        )
        .mappings()
        .one_or_none()
    )
    if exists is None:
        raise HTTPException(status_code=404, detail="viewing not found")

    tenant_name_row = (
        (
            await db.execute(
                text("SELECT name FROM tenants WHERE id = :t"),
                {"t": str(ctx.tenant_id)},
            )
        )
        .mappings()
        .one()
    )

    # Delegate the update + email side-effects to the service.
    await viewings_service.update_viewing_status(
        viewing_id=viewing_id,
        tenant_id=ctx.tenant_id,
        tenant_name=tenant_name_row["name"],
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        new_status=body.status,
    )

    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action=f"viewing.{body.status}",
        entity_type="viewing_request",
        entity_id=viewing_id,
        diff={"status": body.status},
    )
    await db.commit()

    # Re-fetch to include property_id and joined room/property fields.
    async with AsyncSessionLocal() as session:
        await session.execute(
            text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
            {"setting_value": str(ctx.tenant_id)},
        )
        row = (
            (
                await session.execute(
                    text("""
                    SELECT
                        v.id, v.room_id, v.preferred_datetime, v.alternate_datetime,
                        v.status, v.notes, v.confirmed_by, v.confirmed_at, v.created_at,
                        r.name AS room_name,
                        p.id AS property_id, p.name AS property_name,
                        g.email_encrypted, g.phone_encrypted, g.name AS guest_name
                    FROM viewing_requests v
                    JOIN rooms r ON r.id = v.room_id
                    JOIN properties p ON p.id = r.property_id
                    JOIN guests g ON g.id = v.guest_id
                    WHERE v.id = :id
                    """),
                    {"id": str(viewing_id)},
                )
            )
            .mappings()
            .one()
        )
    return await _to_read(dict(row), ctx.tenant_id)


@viewings_router.get("/{viewing_id}/calendar.ics")
async def download_viewing_calendar(
    viewing_id: UUID,
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> Response:
    row = (
        (
            await db.execute(
                text("""
                SELECT
                    v.id, v.preferred_datetime, v.status,
                    g.name AS guest_name,
                    r.name AS room_name,
                    p.name AS property_name, p.address_line1, p.city, p.postcode,
                    t.name AS tenant_name
                FROM viewing_requests v
                JOIN guests g ON g.id = v.guest_id
                JOIN rooms r ON r.id = v.room_id
                JOIN properties p ON p.id = r.property_id
                JOIN tenants t ON t.id = v.tenant_id
                WHERE v.id = :id
                """),
                {"id": str(viewing_id)},
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="viewing not found")
    if row["status"] != "confirmed":
        raise HTTPException(status_code=409, detail="confirm the viewing before adding it")

    location = (
        ", ".join(str(bit) for bit in (row["address_line1"], row["city"], row["postcode"]) if bit)
        or None
    )
    calendar = build_viewing_ics(
        viewing_id=viewing_id,
        tenant_name=str(row["tenant_name"]),
        room_name=str(row["room_name"]),
        property_name=str(row["property_name"]),
        start=row["preferred_datetime"],
        organizer_email=ctx.user.email,
        guest_name=row["guest_name"],
        location=location,
    )
    return Response(
        content=calendar,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="viewing-{viewing_id}.ics"'},
    )
