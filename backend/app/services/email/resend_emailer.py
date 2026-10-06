"""Resend-backed emailer. Enabled when RESEND_API_KEY is set.

Uses their REST API directly (small dependency footprint) rather than pulling
in the official SDK.
"""

from __future__ import annotations

import base64
from typing import Any

import httpx

from app.services.email.base import EmailMessage


class ResendEmailer:
    name: str = "resend"

    def __init__(self, *, api_key: str, default_from: str) -> None:
        self._key = api_key
        self._default_from = default_from

    async def send(self, message: EmailMessage) -> str:
        payload: dict[str, Any] = {
            "from": message.from_addr or self._default_from,
            "to": message.to,
            "subject": message.subject,
            "text": message.text_body,
        }
        if message.html_body:
            payload["html"] = message.html_body
        if message.reply_to:
            payload["reply_to"] = message.reply_to
        if message.attachments:
            payload["attachments"] = [
                {
                    "filename": a.filename,
                    "content": base64.b64encode(a.content).decode(),
                    "content_type": a.content_type,
                }
                for a in message.attachments
            ]

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {self._key}"},
                json=payload,
            )
            resp.raise_for_status()
            return str(resp.json().get("id", ""))
