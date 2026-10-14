"""Phase 9 acceptance gate:
guest → viewing request → manager email → confirm → guest email with ICS.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from app.services import email as email_service
from app.services.email import outbox
from app.services.email.base import EmailMessage
from app.services.ics import build_viewing_ics


async def _signup(client: AsyncClient) -> tuple[str, str]:
    unique = uuid.uuid4().hex[:6]
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": f"viewowner-{unique}@example.com",
            "password": "correct-horse-battery-staple",
            "workspace_name": f"View {unique}",
        },
    )
    assert r.status_code == 201
    token = r.json()["token"]["access_token"]
    tenant = await client.get(
        "/api/v1/tenants/current", headers={"Authorization": f"Bearer {token}"}
    )
    return token, tenant.json()["slug"]


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _seed_property_and_room(client: AsyncClient, token: str) -> tuple[str, str]:
    prop = await client.post(
        "/api/v1/properties",
        json={
            "name": "Viewing House",
            "type": "student",
            "city": "Bradford",
            "address_line1": "12 High Street",
            "postcode": "BD1 1AA",
        },
        headers=_h(token),
    )
    pid = prop.json()["id"]
    room = await client.post(
        f"/api/v1/properties/{pid}/rooms",
        json={
            "name": "Room 204",
            "room_type": "en_suite",
            "price_amount": "149",
            "price_period": "week",
        },
        headers=_h(token),
    )
    return pid, room.json()["id"]


@pytest.fixture(autouse=True)
def _clear_outbox() -> None:
    outbox.clear()


async def test_full_viewing_flow(client: AsyncClient) -> None:
    owner_token, slug = await _signup(client)
    _pid, room_id = await _seed_property_and_room(client, owner_token)

    # Guest opens chat session, then submits a viewing request from the widget.
    session = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug})).json()

    preferred = (datetime.now(tz=UTC) + timedelta(days=3, hours=2)).replace(microsecond=0)
    r = await client.post(
        f"/api/v1/chat/{session['session_id']}/viewings",
        json={
            "room_id": room_id,
            "preferred_datetime": preferred.isoformat(),
            "guest_email": "steady.manny@example.com",
            "guest_name": "Steady Manny",
            "guest_phone": "+44 7000 000000",
            "notes": "Would love a tour of the study areas too.",
        },
        headers={"X-Chat-Session-Token": session["session_token"]},
    )
    assert r.status_code == 201, r.text
    viewing = r.json()
    assert viewing["status"] == "pending"
    assert viewing["room_name"] == "Room 204"

    # Manager email should be in the outbox already.
    assert outbox, "manager should have received a new-request email"
    manager_mail = outbox[-1]
    assert "New viewing request" in manager_mail.subject
    assert "Room 204" in manager_mail.text_body
    assert "steady.manny@example.com" in manager_mail.text_body

    # Dashboard: owner sees the pending viewing.
    inbox = (await client.get("/api/v1/viewings", headers=_h(owner_token))).json()
    assert len(inbox) == 1
    assert inbox[0]["id"] == viewing["id"]

    # Manager confirms — this triggers the guest email + ICS attachment.
    outbox.clear()
    conf = await client.patch(
        f"/api/v1/viewings/{viewing['id']}",
        json={"status": "confirmed"},
        headers=_h(owner_token),
    )
    assert conf.status_code == 200, conf.text
    assert conf.json()["status"] == "confirmed"
    assert conf.json()["confirmed_by"] is not None

    assert outbox, "guest should have received a confirmation email"
    guest_mail = outbox[-1]
    assert "confirmed" in guest_mail.subject.lower()
    assert guest_mail.to == ["steady.manny@example.com"]
    assert len(guest_mail.attachments) == 1
    ics = guest_mail.attachments[0]
    assert ics.content_type == "text/calendar"
    assert ics.filename.endswith(".ics")
    ics_text = ics.content.decode()
    assert "BEGIN:VCALENDAR" in ics_text and "END:VCALENDAR" in ics_text
    assert "SUMMARY:" in ics_text
    assert "Room 204" in ics_text
    assert "12 High Street" in ics_text

    # Staff can add the same confirmed appointment to any calendar without a
    # Google or Microsoft OAuth setup.
    calendar = await client.get(
        f"/api/v1/viewings/{viewing['id']}/calendar.ics",
        headers=_h(owner_token),
    )
    assert calendar.status_code == 200, calendar.text
    assert calendar.headers["content-type"].startswith("text/calendar")
    assert "attachment" in calendar.headers["content-disposition"]
    assert "Room 204" in calendar.text
    assert "12 High Street" in calendar.text

    completed = await client.patch(
        f"/api/v1/viewings/{viewing['id']}",
        json={"status": "completed"},
        headers=_h(owner_token),
    )
    assert completed.status_code == 200
    overview = (await client.get("/api/v1/analytics/overview", headers=_h(owner_token))).json()
    assert overview["viewings_confirmed"] == 1
    assert overview["viewing_confirmation_rate"] == 100


async def test_decline_flow_sends_apology_no_ics(client: AsyncClient) -> None:
    owner_token, slug = await _signup(client)
    _pid, room_id = await _seed_property_and_room(client, owner_token)
    session = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug})).json()

    r = await client.post(
        f"/api/v1/chat/{session['session_id']}/viewings",
        json={
            "room_id": room_id,
            "preferred_datetime": (datetime.now(tz=UTC) + timedelta(days=1)).isoformat(),
            "guest_email": "decline@example.com",
            "guest_name": "Decline Test",
        },
        headers={"X-Chat-Session-Token": session["session_token"]},
    )
    viewing_id = r.json()["id"]
    outbox.clear()

    dec = await client.patch(
        f"/api/v1/viewings/{viewing_id}",
        json={"status": "declined"},
        headers=_h(owner_token),
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "declined"

    assert outbox, "guest should be notified of decline"
    mail = outbox[-1]
    assert mail.to == ["decline@example.com"]
    assert not mail.attachments, "no ICS on decline"

    calendar = await client.get(
        f"/api/v1/viewings/{viewing_id}/calendar.ics",
        headers=_h(owner_token),
    )
    assert calendar.status_code == 409


async def test_email_outage_does_not_fail_persisted_viewing(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    class FailingEmailer:
        name = "resend"

        async def send(self, message: EmailMessage) -> str:
            raise RuntimeError("simulated provider outage")

    sentry_events: list[str] = []
    monkeypatch.setattr(email_service, "_provider", FailingEmailer())
    monkeypatch.setattr(
        email_service.sentry_sdk,
        "capture_message",
        lambda message, **_kwargs: sentry_events.append(message),
    )

    owner_token, slug = await _signup(client)
    _pid, room_id = await _seed_property_and_room(client, owner_token)
    session = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug})).json()

    created = await client.post(
        f"/api/v1/chat/{session['session_id']}/viewings",
        json={
            "room_id": room_id,
            "preferred_datetime": (datetime.now(tz=UTC) + timedelta(days=1)).isoformat(),
            "guest_email": "outage@example.com",
            "guest_name": "Outage Test",
        },
        headers={"X-Chat-Session-Token": session["session_token"]},
    )
    assert created.status_code == 201, created.text

    confirmed = await client.patch(
        f"/api/v1/viewings/{created.json()['id']}",
        json={"status": "confirmed"},
        headers=_h(owner_token),
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "confirmed"
    assert sentry_events == ["email delivery failed", "email delivery failed"]


async def test_viewing_tenant_isolation(client: AsyncClient) -> None:
    tok_a, slug_a = await _signup(client)
    tok_b, _ = await _signup(client)
    _pid, room_id = await _seed_property_and_room(client, tok_a)

    session = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug_a})).json()
    await client.post(
        f"/api/v1/chat/{session['session_id']}/viewings",
        json={
            "room_id": room_id,
            "preferred_datetime": (datetime.now(tz=UTC) + timedelta(days=1)).isoformat(),
            "guest_email": "iso@example.com",
        },
        headers={"X-Chat-Session-Token": session["session_token"]},
    )

    a = (await client.get("/api/v1/viewings", headers=_h(tok_a))).json()
    b = (await client.get("/api/v1/viewings", headers=_h(tok_b))).json()
    assert len(a) == 1
    assert b == [], "tenant B must not see tenant A's viewings"


def test_ics_builder_is_well_formed() -> None:
    from uuid import uuid4

    ics = build_viewing_ics(
        viewing_id=uuid4(),
        tenant_name="Steady Manor",
        room_name="Room 204",
        property_name="Bradford House",
        start=datetime(2026, 9, 5, 15, 0, tzinfo=UTC),
        organizer_email="host@example.com",
        guest_name="Steady Manny",
        location="12 High Street, Bradford",
    )
    body = ics.decode()
    for required in (
        "BEGIN:VCALENDAR",
        "PRODID:",
        "VERSION:2.0",
        "BEGIN:VEVENT",
        "DTSTART:20260905T150000Z",
        "DTEND:20260905T153000Z",
        "SUMMARY:Viewing: Room 204 at Bradford House",
        "STATUS:CONFIRMED",
        "END:VEVENT",
        "END:VCALENDAR",
    ):
        assert required in body, f"missing: {required!r}\n\n{body}"
