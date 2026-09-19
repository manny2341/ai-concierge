"""Deterministic in-process emailer.

Every message goes into ``outbox`` (a module-level list) so tests can assert
on subject / body / attachments without touching an SMTP server. Also logs
a single structured line for hands-on debugging in `docker compose logs`.
"""

from __future__ import annotations

from uuid import uuid4

from app.logging_config import get_logger
from app.services.email.base import EmailMessage

# Module-level so both the mock provider and tests share the same buffer.
outbox: list[EmailMessage] = []


class MockEmailer:
    name: str = "mock"

    async def send(self, message: EmailMessage) -> str:
        outbox.append(message)
        log = get_logger("email.mock")
        log.info(
            "email.send",
            to=message.to,
            subject=message.subject,
            attachments=[a.filename for a in message.attachments],
        )
        return f"mock-{uuid4().hex[:12]}"
