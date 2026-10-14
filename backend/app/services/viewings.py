"""Viewing-request orchestration.

Two flows:
  * Guest requests a viewing → upsert guest row + insert viewing_request
    → notify the workspace's owners/managers.
  * Manager confirms (or declines) → update status → email the guest, with an
    ICS attachment on confirmation.
  * Guest asks for a person → persist a dashboard escalation first, then notify
    the workspace. Email delivery is deliberately not the source of truth.

PII at rest: guest email + phone are AES-GCM encrypted with the tenant's DEK
(see ``app.services.crypto``). Rows written before Phase 10's cutover are
plaintext bytes; the decrypt helper falls back to UTF-8 for those.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.session import AsyncSessionLocal
from app.services.crypto import decrypt_for_tenant, encrypt_for_tenant
from app.services.email import EmailAttachment, EmailMessage, send_email_safely
from app.services.ics import build_viewing_ics


async def _set_tenant(session: AsyncSession, tenant_id: UUID | str) -> None:
    await session.execute(
        text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
        {"setting_value": str(tenant_id)},
    )


def _email_hash(email: str, tenant_id: UUID | str) -> bytes:
    """Deterministic per-tenant hash so we can dedupe guests without decrypting.
    Not a security boundary — real HMAC with per-tenant key ships in Phase 10.
    """
    return hashlib.sha256(f"{tenant_id}:{email.strip().lower()}".encode()).digest()


async def _upsert_guest(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    email: str,
    name: str | None,
    phone: str | None,
) -> UUID:
    e_hash = _email_hash(email, tenant_id)
    existing = (
        (
            await session.execute(
                text("SELECT id FROM guests " "WHERE tenant_id = :t AND email_hash = :h"),
                {"t": str(tenant_id), "h": e_hash},
            )
        )
        .mappings()
        .one_or_none()
    )
    if existing:
        phone_ct = (
            await encrypt_for_tenant(session, tenant_id, phone, aad=b"guest.phone")
            if phone
            else None
        )
        if name or phone_ct:
            await session.execute(
                text(
                    "UPDATE guests SET "
                    "name = COALESCE(:name, name), "
                    "phone_encrypted = COALESCE(:phone, phone_encrypted), "
                    "updated_at = now() "
                    "WHERE id = :id"
                ),
                {
                    "name": name,
                    "phone": phone_ct,
                    "id": str(existing["id"]),
                },
            )
        return UUID(str(existing["id"]))

    guest_id = uuid4()
    email_ct = await encrypt_for_tenant(session, tenant_id, email, aad=b"guest.email")
    phone_ct = (
        await encrypt_for_tenant(session, tenant_id, phone, aad=b"guest.phone") if phone else None
    )
    await session.execute(
        text(
            "INSERT INTO guests "
            "(id, tenant_id, email_encrypted, email_hash, phone_encrypted, name, consent_at) "
            "VALUES (:id, :t, :ee, :eh, :pe, :n, :ca)"
        ),
        {
            "id": str(guest_id),
            "t": str(tenant_id),
            "ee": email_ct,
            "eh": e_hash,
            "pe": phone_ct,
            "n": name,
            "ca": datetime.now(tz=UTC),
        },
    )
    return guest_id


async def _members_to_notify(tenant_id: UUID) -> list[str]:
    """Return email addresses of owners + managers in this tenant."""
    async with AsyncSessionLocal() as session:
        rows = (
            (
                await session.execute(
                    text(
                        "SELECT u.email "
                        "FROM users u JOIN users_tenants ut ON ut.user_id = u.id "
                        "WHERE ut.tenant_id = :t AND ut.role IN ('owner', 'manager')"
                    ),
                    {"t": str(tenant_id)},
                )
            )
            .mappings()
            .all()
        )
    return [r["email"] for r in rows]


async def _tenant_name(tenant_id: UUID) -> str:
    async with AsyncSessionLocal() as session:
        row = (
            (
                await session.execute(
                    text("SELECT name FROM tenants WHERE id = :t"), {"t": str(tenant_id)}
                )
            )
            .mappings()
            .one()
        )
    return str(row["name"])


async def _load_room_context(session: AsyncSession, room_id: UUID) -> dict[str, Any]:
    row = (
        (
            await session.execute(
                text("""
                SELECT
                    r.id AS room_id, r.name AS room_name,
                    r.price_amount, r.price_currency, r.price_period,
                    p.id AS property_id, p.name AS property_name,
                    p.address_line1, p.address_line2, p.city, p.postcode
                FROM rooms r
                JOIN properties p ON p.id = r.property_id
                WHERE r.id = :r
                """),
                {"r": str(room_id)},
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise ValueError("room not found")
    return dict(row)


async def create_viewing_request(
    *,
    tenant_id: UUID,
    room_id: UUID,
    guest_email: str,
    guest_name: str | None,
    guest_phone: str | None,
    preferred_datetime: datetime,
    alternate_datetime: datetime | None,
    notes: str | None,
    conversation_id: UUID | None = None,
) -> UUID:
    """Create the request + notify workspace members. Returns viewing id."""
    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        # Confirm the room exists in this tenant (RLS handles cross-tenant).
        room_ctx = await _load_room_context(session, room_id)

        guest_id = await _upsert_guest(
            session,
            tenant_id=tenant_id,
            email=guest_email,
            name=guest_name,
            phone=guest_phone,
        )
        viewing_id = uuid4()
        await session.execute(
            text(
                "INSERT INTO viewing_requests "
                "(id, tenant_id, conversation_id, room_id, guest_id, "
                " preferred_datetime, alternate_datetime, status, notes) "
                "VALUES (:id, :t, :cid, :rid, :gid, :pd, :ad, 'pending', :n)"
            ),
            {
                "id": str(viewing_id),
                "t": str(tenant_id),
                "cid": str(conversation_id) if conversation_id else None,
                "rid": str(room_id),
                "gid": str(guest_id),
                "pd": preferred_datetime,
                "ad": alternate_datetime,
                "n": notes,
            },
        )
        await session.commit()

    # Notify staff (mock: logs; real: Resend). Never block the caller on errors.
    to_addrs = await _members_to_notify(tenant_id)
    if to_addrs:
        tenant_name = await _tenant_name(tenant_id)
        subject = f"[{tenant_name}] New viewing request — {room_ctx['room_name']}"
        body = (
            f"A guest has requested a viewing.\n\n"
            f"Room: {room_ctx['room_name']} at {room_ctx['property_name']}\n"
            f"When: {preferred_datetime:%A %d %B %Y, %H:%M UTC}\n"
            f"Guest: {guest_name or '(no name)'} · {guest_email}"
            f"{(' · ' + guest_phone) if guest_phone else ''}\n"
            f"\nConfirm or decline in your dashboard."
        )
        settings = get_settings()
        await send_email_safely(
            EmailMessage(
                to=to_addrs,
                subject=subject,
                text_body=body,
                from_addr=settings.email_from,
                reply_to=guest_email,
            ),
            notification_type="viewing.requested.staff",
        )
    return viewing_id


async def create_human_handoff(
    *,
    tenant_id: UUID,
    conversation_id: UUID,
    guest_email: str,
    guest_name: str | None,
    guest_phone: str | None,
    message: str | None,
) -> bool:
    """Persist and notify a human-handoff request.

    Returns ``True`` when this call created a new escalation. Repeated submits
    while the conversation is already waiting for staff are idempotent, which
    prevents double-clicks from generating duplicate notifications.
    """

    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        conversation = (
            (
                await session.execute(
                    text(
                        "SELECT status FROM conversations "
                        "WHERE id = :id AND tenant_id = :tenant_id FOR UPDATE"
                    ),
                    {"id": str(conversation_id), "tenant_id": str(tenant_id)},
                )
            )
            .mappings()
            .one_or_none()
        )
        if conversation is None:
            raise ValueError("conversation not found")
        if conversation["status"] == "needs_attention":
            return False

        guest_id = await _upsert_guest(
            session,
            tenant_id=tenant_id,
            email=guest_email,
            name=guest_name,
            phone=guest_phone,
        )
        await session.execute(
            text(
                "UPDATE conversations "
                "SET guest_id = :guest_id, status = 'needs_attention', ended_at = NULL, "
                "metadata = COALESCE(metadata, '{}'::jsonb) || "
                "jsonb_build_object('handoff_requested_at', to_jsonb(now())) "
                "WHERE id = :id"
            ),
            {"guest_id": str(guest_id), "id": str(conversation_id)},
        )
        if message:
            await session.execute(
                text(
                    "INSERT INTO messages "
                    "(id, tenant_id, conversation_id, role, content) "
                    "VALUES (:id, :tenant_id, :conversation_id, 'system', :content)"
                ),
                {
                    "id": str(uuid4()),
                    "tenant_id": str(tenant_id),
                    "conversation_id": str(conversation_id),
                    "content": f"Guest requested a human reply: {message}",
                },
            )
        await session.commit()

    to_addrs = await _members_to_notify(tenant_id)
    if to_addrs:
        tenant_name = await _tenant_name(tenant_id)
        body = (
            "A guest has asked to speak with a person. The request is saved in your "
            "conversation inbox even if this notification is delayed.\n\n"
            f"Guest: {guest_name or '(no name)'} · {guest_email}"
            f"{(' · ' + guest_phone) if guest_phone else ''}\n"
            + (f"Message: {message}\n" if message else "")
            + "\nOpen the dashboard conversation inbox to reply and mark it resolved."
        )
        settings = get_settings()
        await send_email_safely(
            EmailMessage(
                to=to_addrs,
                subject=f"[{tenant_name}] Guest needs a human reply",
                text_body=body,
                from_addr=settings.email_from,
                reply_to=guest_email,
            ),
            notification_type="conversation.handoff.staff",
        )
    return True


async def update_viewing_status(
    *,
    viewing_id: UUID,
    tenant_id: UUID,
    tenant_name: str,
    actor_user_id: UUID,
    actor_email: str,
    new_status: str,  # confirmed | declined | cancelled | completed | no_show
) -> dict[str, Any]:
    """Update status + notify guest. Returns the fresh viewing row."""
    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        confirmed_at = datetime.now(tz=UTC) if new_status == "confirmed" else None
        await session.execute(
            text(
                "UPDATE viewing_requests "
                "SET status = :s, confirmed_by = :cb, confirmed_at = :ca "
                "WHERE id = :id"
            ),
            {
                "s": new_status,
                "cb": str(actor_user_id) if new_status == "confirmed" else None,
                "ca": confirmed_at,
                "id": str(viewing_id),
            },
        )

        row = (
            (
                await session.execute(
                    text("""
                    SELECT
                        v.id, v.preferred_datetime, v.alternate_datetime, v.status,
                        v.notes,
                        g.email_encrypted, g.name AS guest_name,
                        r.name AS room_name, r.price_amount, r.price_currency, r.price_period,
                        p.name AS property_name, p.address_line1, p.city, p.postcode
                    FROM viewing_requests v
                    JOIN guests g ON g.id = v.guest_id
                    JOIN rooms r ON r.id = v.room_id
                    JOIN properties p ON p.id = r.property_id
                    WHERE v.id = :id
                    """),
                    {"id": str(viewing_id)},
                )
            )
            .mappings()
            .one()
        )
        await session.commit()

    guest_email = None
    if row["email_encrypted"]:
        async with AsyncSessionLocal() as dec_session:
            guest_email = await decrypt_for_tenant(
                dec_session,
                tenant_id,
                bytes(row["email_encrypted"]),
                aad=b"guest.email",
            )

    # Assemble + send guest email.
    if guest_email:
        settings = get_settings()
        if new_status == "confirmed":
            location_bits = [b for b in (row["address_line1"], row["city"], row["postcode"]) if b]
            location = ", ".join(location_bits) or None
            ics = build_viewing_ics(
                viewing_id=viewing_id,
                tenant_name=tenant_name,
                room_name=row["room_name"],
                property_name=row["property_name"],
                start=row["preferred_datetime"],
                organizer_email=actor_email,
                guest_name=row["guest_name"],
                location=location,
            )
            subject = f"[{tenant_name}] Viewing confirmed — {row['room_name']}"
            body = (
                f"Your viewing is confirmed.\n\n"
                f"Room: {row['room_name']} at {row['property_name']}\n"
                f"When: {row['preferred_datetime']:%A %d %B %Y, %H:%M UTC}\n"
                + (f"Where: {location}\n" if location else "")
                + "\nThe calendar invite (.ics) is attached."
            )
            await send_email_safely(
                EmailMessage(
                    to=[guest_email],
                    subject=subject,
                    text_body=body,
                    from_addr=settings.email_from,
                    reply_to=actor_email,
                    attachments=[
                        EmailAttachment(
                            filename="viewing.ics",
                            content_type="text/calendar",
                            content=ics,
                        )
                    ],
                ),
                notification_type="viewing.confirmed.guest",
            )
        elif new_status == "declined":
            subject = f"[{tenant_name}] Viewing request update"
            body = (
                f"Unfortunately your requested viewing for {row['room_name']} at "
                f"{row['property_name']} couldn't be accommodated for that slot.\n"
                f"Reply to this email to arrange another time."
            )
            await send_email_safely(
                EmailMessage(
                    to=[guest_email],
                    subject=subject,
                    text_body=body,
                    from_addr=settings.email_from,
                    reply_to=actor_email,
                ),
                notification_type="viewing.declined.guest",
            )

    return dict(row)
