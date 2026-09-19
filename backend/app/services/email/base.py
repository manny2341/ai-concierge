from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class EmailAttachment:
    filename: str
    content_type: str
    content: bytes


@dataclass
class EmailMessage:
    to: list[str]
    subject: str
    text_body: str
    html_body: str | None = None
    from_addr: str | None = None
    reply_to: str | None = None
    attachments: list[EmailAttachment] = field(default_factory=list)


class Emailer(Protocol):
    name: str

    async def send(self, message: EmailMessage) -> str:
        """Send the message. Return a provider message id (for logging/tracing)."""
        ...
