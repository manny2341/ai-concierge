"""Minimal iCalendar (RFC 5545) builder for viewing confirmation emails.

Only the fields Apple / Google / Outlook care about. No recurrence, no
attendees, no attachments — a viewing confirmation is a single event.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

_LINE_BREAK = "\r\n"


def _fold(line: str) -> str:
    """RFC 5545 §3.1 line-folding: continuation lines begin with a single space."""
    if len(line) <= 75:
        return line
    parts = [line[:75]]
    rest = line[75:]
    while rest:
        parts.append(" " + rest[:74])
        rest = rest[74:]
    return _LINE_BREAK.join(parts)


def _escape(v: str) -> str:
    return (
        v.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _fmt_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def build_viewing_ics(
    *,
    viewing_id: UUID,
    tenant_name: str,
    room_name: str,
    property_name: str | None,
    start: datetime,
    duration_minutes: int = 30,
    organizer_email: str,
    guest_name: str | None,
    location: str | None = None,
) -> bytes:
    end = start + timedelta(minutes=duration_minutes)
    title = f"Viewing: {room_name}" + (f" at {property_name}" if property_name else "")
    description = (
        f"Room viewing arranged via {tenant_name}. "
        + (f"Guest: {guest_name}. " if guest_name else "")
        + "See you soon!"
    )

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//AI Concierge//viewing//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:REQUEST",
        "BEGIN:VEVENT",
        f"UID:{viewing_id}@ai-concierge",
        f"DTSTAMP:{_fmt_utc(datetime.now(tz=timezone.utc))}",
        f"DTSTART:{_fmt_utc(start)}",
        f"DTEND:{_fmt_utc(end)}",
        f"SUMMARY:{_escape(title)}",
        f"DESCRIPTION:{_escape(description)}",
        f"ORGANIZER:mailto:{organizer_email}",
        "STATUS:CONFIRMED",
        "SEQUENCE:0",
    ]
    if location:
        lines.append(f"LOCATION:{_escape(location)}")
    lines += ["END:VEVENT", "END:VCALENDAR"]

    return _LINE_BREAK.join(_fold(l) for l in lines).encode("utf-8")
