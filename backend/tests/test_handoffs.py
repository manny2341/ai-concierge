"""Guest-to-human handoff: durable inbox state, notification, and resolution."""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient

from app.services import email as email_service
from app.services.email import outbox
from app.services.email.base import EmailMessage


async def _signup(client: AsyncClient) -> tuple[str, str]:
    unique = uuid.uuid4().hex[:8]
    response = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": f"handoff-owner-{unique}@example.com",
            "password": "correct-horse-battery-staple",
            "workspace_name": f"Handoff {unique}",
        },
    )
    assert response.status_code == 201, response.text
    token = response.json()["token"]["access_token"]
    tenant = await client.get(
        "/api/v1/tenants/current", headers={"Authorization": f"Bearer {token}"}
    )
    return token, tenant.json()["slug"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def _clear_outbox() -> None:
    outbox.clear()


async def test_handoff_is_pinned_to_inbox_and_can_be_resolved(client: AsyncClient) -> None:
    owner_token, slug = await _signup(client)
    session = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug})).json()
    handoff_url = f"/api/v1/chat/{session['session_id']}/handoff"
    chat_headers = {"X-Chat-Session-Token": session["session_token"]}

    requested = await client.post(
        handoff_url,
        json={
            "guest_email": "guest-needs-help@example.com",
            "guest_name": "Guest Needs Help",
            "guest_phone": "+44 7000 111222",
            "message": "Please help me compare the two studios.",
        },
        headers=chat_headers,
    )
    assert requested.status_code == 202, requested.text
    assert requested.json()["already_requested"] is False
    assert outbox and "needs a human" in outbox[-1].subject.lower()

    inbox = (await client.get("/api/v1/conversations", headers=_auth(owner_token))).json()
    assert inbox[0]["id"] == session["session_id"]
    assert inbox[0]["status"] == "needs_attention"

    detail = (
        await client.get(
            f"/api/v1/conversations/{session['session_id']}", headers=_auth(owner_token)
        )
    ).json()
    assert detail["guest_email"] == "guest-needs-help@example.com"
    assert detail["guest_name"] == "Guest Needs Help"
    assert detail["guest_phone"] == "+44 7000 111222"
    assert any("compare the two studios" in message["content"] for message in detail["messages"])

    # A double-submit is idempotent: the queue remains correct and staff do not
    # receive duplicate emails.
    notification_count = len(outbox)
    repeated = await client.post(
        handoff_url,
        json={"guest_email": "guest-needs-help@example.com"},
        headers=chat_headers,
    )
    assert repeated.status_code == 202
    assert repeated.json()["already_requested"] is True
    assert len(outbox) == notification_count

    # Escalating does not disable the assistant while the guest waits.
    chat_reply = await client.post(
        f"/api/v1/chat/{session['session_id']}/message",
        json={"content": "Can I keep browsing while I wait?"},
        headers=chat_headers,
    )
    assert chat_reply.status_code == 200

    resolved = await client.patch(
        f"/api/v1/conversations/{session['session_id']}",
        json={"status": "resolved"},
        headers=_auth(owner_token),
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["ended_at"] is not None

    analytics = (await client.get("/api/v1/analytics/overview", headers=_auth(owner_token))).json()
    assert analytics["human_handoffs_total"] == 1
    assert analytics["human_handoffs_pending"] == 0


async def test_handoff_survives_notification_outage(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    class FailingEmailer:
        name = "resend"

        async def send(self, message: EmailMessage) -> str:
            raise RuntimeError("simulated provider outage")

    events: list[str] = []
    monkeypatch.setattr(email_service, "_provider", FailingEmailer())
    monkeypatch.setattr(
        email_service.sentry_sdk,
        "capture_message",
        lambda message, **_kwargs: events.append(message),
    )

    owner_token, slug = await _signup(client)
    session = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug})).json()
    response = await client.post(
        f"/api/v1/chat/{session['session_id']}/handoff",
        json={"guest_email": "outage-handoff@example.com"},
        headers={"X-Chat-Session-Token": session["session_token"]},
    )
    assert response.status_code == 202, response.text
    assert events == ["email delivery failed"]

    inbox = (await client.get("/api/v1/conversations", headers=_auth(owner_token))).json()
    assert inbox[0]["status"] == "needs_attention"


async def test_other_tenant_cannot_resolve_handoff(client: AsyncClient) -> None:
    token_a, slug_a = await _signup(client)
    token_b, _slug_b = await _signup(client)
    session = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug_a})).json()
    await client.post(
        f"/api/v1/chat/{session['session_id']}/handoff",
        json={"guest_email": "private-handoff@example.com"},
        headers={"X-Chat-Session-Token": session["session_token"]},
    )

    forbidden = await client.patch(
        f"/api/v1/conversations/{session['session_id']}",
        json={"status": "resolved"},
        headers=_auth(token_b),
    )
    assert forbidden.status_code == 404

    owner_view = await client.get(
        f"/api/v1/conversations/{session['session_id']}", headers=_auth(token_a)
    )
    assert owner_view.json()["status"] == "needs_attention"
