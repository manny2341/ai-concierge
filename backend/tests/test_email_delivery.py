"""Email delivery is best-effort, observable, and PII-safe."""

from __future__ import annotations

from typing import Any

from app.services import email as email_service
from app.services.email import EmailMessage, send_email_safely


class _SuccessfulEmailer:
    name = "test-success"

    async def send(self, message: EmailMessage) -> str:
        return "provider-message-id"


class _FailingEmailer:
    name = "test-failure"

    async def send(self, message: EmailMessage) -> str:
        raise RuntimeError("provider response included guest@example.com")


def _message() -> EmailMessage:
    return EmailMessage(
        to=["guest@example.com"],
        subject="Private viewing subject",
        text_body="Private viewing body",
    )


async def test_success_returns_provider_message_id(monkeypatch: Any) -> None:
    monkeypatch.setattr(email_service, "_provider", _SuccessfulEmailer())

    result = await send_email_safely(_message(), notification_type="viewing.test")

    assert result == "provider-message-id"


async def test_failure_is_swallowed_and_reports_redacted_event(monkeypatch: Any) -> None:
    captured: list[tuple[str, str | None]] = []

    def capture_message(message: str, level: str | None = None) -> None:
        captured.append((message, level))

    monkeypatch.setattr(email_service, "_provider", _FailingEmailer())
    monkeypatch.setattr(email_service.sentry_sdk, "capture_message", capture_message)

    result = await send_email_safely(_message(), notification_type="viewing.test")

    assert result is None
    assert captured == [("email delivery failed", "error")]
    assert "guest@example.com" not in repr(captured)
    assert "Private viewing" not in repr(captured)
