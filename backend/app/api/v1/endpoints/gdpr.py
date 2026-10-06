"""GDPR Data Subject Request endpoints.

  POST /gdpr/export  {email}  → owner-only. Returns everything we hold about
                                the guest identified by email in this tenant.
  POST /gdpr/delete  {email}  → owner-only. Erases the guest + all rows that
                                cascade from them (conversations linked via
                                guest_id, viewing_requests, recommendations).
                                Messages tied to the conversation cascade too.

The email is hashed the same way as ``services.viewings._email_hash`` so we
never need to iterate ciphertext.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, require_role
from app.db.session import AsyncSessionLocal
from app.services.audit import write_audit
from app.services.crypto import decrypt_for_tenant

router = APIRouter(prefix="/gdpr", tags=["gdpr"])


class DsrRequest(BaseModel):
    email: EmailStr


def _hash(email: str, tenant_id: str) -> bytes:
    return hashlib.sha256(f"{tenant_id}:{email.strip().lower()}".encode()).digest()


@router.post("/export")
async def dsr_export(
    body: DsrRequest,
    ctx: TenantContext = Depends(require_role("owner")),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> dict[str, Any]:
    e_hash = _hash(body.email, str(ctx.tenant_id))
    guest = (
        (
            await db.execute(
                text(
                    "SELECT id, name, consent_at, created_at, email_encrypted, phone_encrypted "
                    "FROM guests WHERE email_hash = :h"
                ),
                {"h": e_hash},
            )
        )
        .mappings()
        .one_or_none()
    )
    if guest is None:
        return {"tenant_id": str(ctx.tenant_id), "email": body.email, "records": []}

    guest_id = guest["id"]

    convs = (
        (
            await db.execute(
                text(
                    "SELECT id, session_token, channel, status, preferences, summary, "
                    "       started_at, ended_at "
                    "FROM conversations WHERE guest_id = :g "
                    "ORDER BY started_at DESC"
                ),
                {"g": str(guest_id)},
            )
        )
        .mappings()
        .all()
    )

    conv_ids = [c["id"] for c in convs]
    msgs: Sequence[RowMapping] = []
    if conv_ids:
        msgs = (
            (
                await db.execute(
                    text(
                        "SELECT id, conversation_id, role, content, created_at "
                        "FROM messages WHERE conversation_id = ANY(CAST(:ids AS uuid[])) "
                        "ORDER BY created_at"
                    ),
                    {"ids": "{" + ",".join(str(c) for c in conv_ids) + "}"},
                )
            )
            .mappings()
            .all()
        )

    viewings = (
        (
            await db.execute(
                text(
                    "SELECT id, room_id, preferred_datetime, alternate_datetime, "
                    "       status, notes, created_at "
                    "FROM viewing_requests WHERE guest_id = :g "
                    "ORDER BY preferred_datetime DESC"
                ),
                {"g": str(guest_id)},
            )
        )
        .mappings()
        .all()
    )

    # Decrypt PII for export.
    email_plain = phone_plain = None
    async with AsyncSessionLocal() as s:
        if guest["email_encrypted"]:
            email_plain = await decrypt_for_tenant(
                s,
                ctx.tenant_id,
                bytes(guest["email_encrypted"]),
                aad=b"guest.email",
            )
        if guest["phone_encrypted"]:
            phone_plain = await decrypt_for_tenant(
                s,
                ctx.tenant_id,
                bytes(guest["phone_encrypted"]),
                aad=b"guest.phone",
            )

    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="gdpr.export",
        entity_type="guest",
        entity_id=guest_id,
    )
    await db.commit()

    return {
        "tenant_id": str(ctx.tenant_id),
        "email": body.email,
        "guest": {
            "id": str(guest_id),
            "email": email_plain,
            "phone": phone_plain,
            "name": guest["name"],
            "consent_at": guest["consent_at"].isoformat() if guest["consent_at"] else None,
            "created_at": guest["created_at"].isoformat() if guest["created_at"] else None,
        },
        "conversations": [
            {
                "id": str(c["id"]),
                "channel": c["channel"],
                "status": c["status"],
                "preferences": c["preferences"],
                "summary": c["summary"],
                "started_at": c["started_at"].isoformat() if c["started_at"] else None,
                "ended_at": c["ended_at"].isoformat() if c["ended_at"] else None,
            }
            for c in convs
        ],
        "messages": [
            {
                "id": str(m["id"]),
                "conversation_id": str(m["conversation_id"]),
                "role": m["role"],
                "content": m["content"],
                "created_at": m["created_at"].isoformat() if m["created_at"] else None,
            }
            for m in msgs
        ],
        "viewing_requests": [
            {
                "id": str(v["id"]),
                "room_id": str(v["room_id"]),
                "preferred_datetime": v["preferred_datetime"].isoformat(),
                "alternate_datetime": (
                    v["alternate_datetime"].isoformat() if v["alternate_datetime"] else None
                ),
                "status": v["status"],
                "notes": v["notes"],
                "created_at": v["created_at"].isoformat() if v["created_at"] else None,
            }
            for v in viewings
        ],
    }


@router.post("/delete", status_code=status.HTTP_204_NO_CONTENT)
async def dsr_delete(
    body: DsrRequest,
    ctx: TenantContext = Depends(require_role("owner")),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> None:
    e_hash = _hash(body.email, str(ctx.tenant_id))
    guest = (
        (
            await db.execute(
                text("SELECT id FROM guests WHERE email_hash = :h"),
                {"h": e_hash},
            )
        )
        .mappings()
        .one_or_none()
    )
    if guest is None:
        raise HTTPException(status_code=404, detail="no guest matches that email")

    guest_id = guest["id"]

    # Cascade order: viewing_requests, recommendations (via conversation),
    # conversations → messages cascade automatically, then guests.
    await db.execute(
        text("DELETE FROM viewing_requests WHERE guest_id = :g"),
        {"g": str(guest_id)},
    )
    await db.execute(
        text(
            "DELETE FROM recommendations "
            "WHERE conversation_id IN (SELECT id FROM conversations WHERE guest_id = :g)"
        ),
        {"g": str(guest_id)},
    )
    await db.execute(
        text("DELETE FROM conversations WHERE guest_id = :g"),
        {"g": str(guest_id)},
    )
    await db.execute(
        text("DELETE FROM guests WHERE id = :g"),
        {"g": str(guest_id)},
    )

    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="gdpr.delete",
        entity_type="guest",
        entity_id=guest_id,
        diff={"email_hash": e_hash.hex()},
    )
    await db.commit()
