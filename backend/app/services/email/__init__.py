"""Email provider abstraction.

In dev (no RESEND_API_KEY), MockEmailer stores sent messages in a process-local
outbox for tests + a console-friendly log line. When RESEND_API_KEY is set,
ResendEmailer takes over transparently.
"""

from __future__ import annotations

from app.config import get_settings
from app.services.email.base import Emailer, EmailAttachment, EmailMessage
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


__all__ = [
    "Emailer",
    "EmailAttachment",
    "EmailMessage",
    "MockEmailer",
    "get_emailer",
    "outbox",
]
