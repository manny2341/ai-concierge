"""Email provider abstraction.

In dev (no RESEND_API_KEY), MockEmailer stores sent messages in a process-local
outbox for tests + a console-friendly log line. When RESEND_API_KEY is set,
ResendEmailer takes over transparently.
"""

from __future__ import annotations

import sentry_sdk

from app.config import get_settings
from app.logging_config import get_logger
from app.services.email.base import EmailAttachment, Emailer, EmailMessage
from app.services.email.mock import MockEmailer, outbox

_provider: Emailer | None = None


def get_emailer() -> Emailer:
    global _provider
    if _provider is not None:
        return _provider

    settings = get_settings()
    resend_key = getattr(settings, "resend_api_key", "") or ""
    if resend_key:
        from app.services.email.resend_emailer import ResendEmailer

        _provider = ResendEmailer(
            api_key=resend_key,
            default_from=getattr(settings, "email_from", "concierge@example.com"),
        )
    else:
        _provider = MockEmailer()
    return _provider


async def send_email_safely(
    message: EmailMessage,
    *,
    notification_type: str,
) -> str | None:
    """Deliver an email without turning provider failure into an API failure.

    Viewing state is committed before notifications are attempted. A Resend
    outage must not make the API claim that the viewing mutation failed and
    encourage the caller to submit it again. Report a deliberately redacted
    event instead: message bodies, recipients, provider responses, and the
    exception stack may contain guest PII, so none are attached to Sentry.
    """
    emailer = get_emailer()
    try:
        return await emailer.send(message)
    except Exception as exc:
        error_type = type(exc).__name__
        log = get_logger("email.delivery")
        log.error(
            "email.delivery_failed",
            provider=emailer.name,
            notification_type=notification_type,
            error_type=error_type,
        )

        with sentry_sdk.new_scope() as scope:
            scope.set_tag("email.provider", emailer.name)
            scope.set_tag("email.notification_type", notification_type)
            scope.set_tag("email.error_type", error_type)
            sentry_sdk.capture_message("email delivery failed", level="error")
        return None


__all__ = [
    "EmailAttachment",
    "EmailMessage",
    "Emailer",
    "MockEmailer",
    "get_emailer",
    "outbox",
    "send_email_safely",
]
