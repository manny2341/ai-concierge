"""Deterministic in-process LLM for dev + tests.

* ``stream_chat`` composes a plausible reply from the retrieved-context block
  in the system prompt and the latest user message, streaming word by word.
* ``extract_preferences`` uses regex + keyword matching so tests are stable.

Real Anthropic ships in ``anthropic_provider.py`` — the interface is identical,
so swapping is a one-line change once ``ANTHROPIC_API_KEY`` is set.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator

from app.services.llm.base import ChatMessage, PreferenceExtraction, TokenUsage, UsageSink


def _estimate_tokens(text: str) -> int:
    """Rough token count: ~4 characters per token. Only used by the mock, so
    dev and test totals exercise the accounting without claiming accuracy."""
    return max(1, len(text) // 4)


# ─── Preference extraction rules ─────────────────────────────────────────────

_MONTHS = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)

_ROOM_TYPES = {
    "studio": "studio",
    "en-suite": "en_suite",
    "en suite": "en_suite",
    "ensuite": "en_suite",
    "shared": "shared",
    "single": "single",
    "double": "double",
    "one bed": "1_bed",
    "1 bed": "1_bed",
    "1-bed": "1_bed",
    "two bed": "2_bed",
    "2 bed": "2_bed",
    "2-bed": "2_bed",
    "three bed": "3_bed",
}

_FACILITY_KEYWORDS = {
    "wifi": "wifi",
    "gym": "gym",
    "study desk": "study_desk",
    "study area": "study_area",
    "silent floor": "silent_floor",
    "kitchen": "kitchen_shared",
    "en-suite bath": "en_suite",
    "en suite bath": "en_suite",
    "cinema": "cinema",
    "games room": "games_room",
    "cafe": "cafe",
    "café": "cafe",
    "parking": "parking",
    "balcony": "balcony",
    "terrace": "terrace",
    "pet": "pet_friendly",
}

_LIFESTYLE_KEYWORDS = {
    "quiet": "quiet",
    "silent": "quiet",
    "study": "study",
    "focused": "study",
    "social": "social",
    "party": "social",
    "fitness": "fitness",
    "wheelchair": "wheelchair_accessible",
}


def _extract_budget(text: str) -> tuple[int | None, str | None]:
    period: str | None = None
    if re.search(r"\b(pw|per\s*week|/\s*week|weekly|a\s+week|/wk)\b", text, re.I):
        period = "week"
    elif re.search(r"\b(pm|per\s*month|/\s*month|monthly|a\s+month|/mo)\b", text, re.I):
        period = "month"
    elif re.search(r"\b(pn|per\s*night|/\s*night|nightly|a\s+night)\b", text, re.I):
        period = "night"

    # Explicit currency markers — £900, $900, €900.
    m = re.search(r"[£$€]\s*(\d{2,5})", text)
    if m:
        return int(m.group(1)), period
    # 900 pounds / 900 dollars / 900 gbp / 900 usd / 900£ / 100$
    m = re.search(r"(\d{2,5})\s*(?:pounds?|dollars?|gbp|usd|eur|£|\$|€)", text, re.I)
    if m:
        return int(m.group(1)), period
    # "under X"
    m = re.search(r"under\s+(\d{2,5})", text, re.I)
    if m:
        return int(m.group(1)), period
    # Range "80-100 pw" → use the ceiling.
    m = re.search(r"(\d{2,5})\s*(?:-|–|—|to)\s*(\d{2,5})", text)
    if m:
        return int(m.group(2)), period
    # Bare number when a period was mentioned ("100 pw", "100 per week").
    if period is not None:
        m = re.search(r"\b(\d{2,5})\b", text)
        if m and 20 <= int(m.group(1)) <= 5000:
            return int(m.group(1)), period
    return None, period


_WORD_NUM = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}


def _num_from(token: str) -> int | None:
    token = token.strip().lower()
    if token.isdigit():
        return int(token)
    return _WORD_NUM.get(token)


def _extract_duration(text: str) -> int | None:
    """Find '<N> months' or '<N> years' — N can be a digit or a word (one..twelve)."""
    for unit, factor in (("months?", 1), ("years?", 12)):
        for m in re.finditer(rf"\b(\d{{1,2}}|[a-zA-Z]+)\s+{unit}\b", text, re.I):
            n = _num_from(m.group(1))
            if n is not None:
                return n * factor
    if re.search(r"academic\s+year", text, re.I):
        return 10
    return None


def _extract_occupants(text: str) -> int | None:
    m = re.search(r"(\d)\s*(?:people|persons|occupants|of us)", text, re.I)
    if m:
        return int(m.group(1))
    if re.search(r"\bjust\s+me\b|\bmyself\b|\bsolo\b", text, re.I):
        return 1
    return None


def _extract_month(text: str) -> str | None:
    lower = text.lower()
    for m in _MONTHS:
        if m in lower:
            return m.capitalize()
    return None


def _match_first(text: str, mapping: dict[str, str]) -> str | None:
    lower = text.lower()
    for key, value in mapping.items():
        if key in lower:
            return value
    return None


def _collect(text: str, mapping: dict[str, str]) -> list[str]:
    lower = text.lower()
    return sorted({v for k, v in mapping.items() if k in lower})


# ─── Response composition ────────────────────────────────────────────────────

_UNKNOWN_PROMPTS: dict[str, list[str]] = {
    "budget_max": [
        "What's your budget per week or month?",
        "No worries — even a rough range works, like £150–£250 per week.",
        'I might have missed that. Just a ballpark, e.g. "around £200 pw" or "$150 a night".',
    ],
    "room_type": [
        "Any preference on room type — studio, en-suite, or shared?",
        "Do you prefer your own space (studio / en-suite) or happy to share (shared / twin)?",
    ],
    "move_in_month": [
        "When would you like to move in?",
        'Even a month like "September" or "early next year" is fine.',
    ],
    "duration_months": [
        "And how long are you looking to stay?",
        "A rough number of months works — 3, 6, 12?",
    ],
    "facilities": [
        "Anything you can't live without — gym, quiet study space, kitchen?",
        "Any dealbreakers? Things like wifi, en-suite bath, silent floor, gym...",
    ],
    "location": [
        "Which area are you looking in?",
        "Any city or neighbourhood you'd like to be in?",
    ],
}

_LEAD_INS = (
    "Got it, thanks.",
    "Understood.",
    "Perfect.",
    "Great.",
    "Noted.",
)

_ORDER = ("budget_max", "room_type", "move_in_month", "duration_months", "facilities")


def _times_field_asked(messages: list[ChatMessage], field: str) -> int:
    """Count how many past assistant turns already prompted for this field."""
    if field not in _UNKNOWN_PROMPTS:
        return 0
    # Match on the first prompt's first ~4 words — cheap fingerprint.
    signature = _UNKNOWN_PROMPTS[field][0].lower().split()[:4]
    key = " ".join(signature)
    return sum(1 for m in messages if m.role == "assistant" and key in m.content.lower())


def _extract_context(system: str) -> str:
    """The chat service embeds retrieved chunks between the markers below.
    Pulling them out lets us cite them without re-embedding the whole prompt."""
    m = re.search(r"<retrieved_context>(.*?)</retrieved_context>", system, re.S)
    return (m.group(1).strip() if m else "").strip()


def _compose_response(system: str, messages: list[ChatMessage]) -> str:
    user_msgs = [m.content for m in messages if m.role == "user"]
    if not user_msgs:
        return "Hi! I'm the AI concierge. Tell me what kind of room you're looking for."

    latest = user_msgs[-1].lower()
    context = _extract_context(system)

    # If the system prompt marks preferences complete, present recommendations.
    if "<preferences_complete>true</preferences_complete>" in system:
        if context:
            return (
                "Based on what you've told me, I've found a couple of good matches. "
                "See the rooms below — each shows how it lines up with your preferences. "
                "Want to book a viewing?"
            )
        return (
            "Thanks — I've got everything I need. Give me a moment while I pull up the "
            "best matches for you."
        )

    # If the message looks like a question and we have retrieved context, quote it.
    if context and any(
        k in latest for k in ("policy", "rule", "allow", "can i", "is there", "what")
    ):
        snippet = context.split("\n\n")[0][:280].strip()
        return (
            f"Great question. Here's what our policies say: “{snippet}”. "
            "Anything else you'd like me to check?"
        )

    # Otherwise ask for the next missing preference. If we've asked before,
    # rotate to a rephrased version so the guest doesn't feel ignored.
    missing_hint = system.partition("<next_missing>")[2].partition("</next_missing>")[0].strip()
    if missing_hint and missing_hint in _UNKNOWN_PROMPTS:
        variants = _UNKNOWN_PROMPTS[missing_hint]
        already_asked = _times_field_asked(messages, missing_hint)
        prompt = variants[min(already_asked, len(variants) - 1)]
        # Skip the "Got it, thanks." lead-in on retries — feels tone-deaf.
        if already_asked == 0:
            return f"Got it, thanks. {prompt}"
        return prompt

    return (
        "Understood. Could you tell me a bit more about what you're looking for — "
        "budget, room type, and roughly when you'd like to move in?"
    )


# ─── Provider ────────────────────────────────────────────────────────────────


class MockLLM:
    name: str = "mock"

    async def stream_chat(
        self,
        *,
        system: str,
        messages: list[ChatMessage],
        max_tokens: int = 800,
        on_usage: UsageSink | None = None,
    ) -> AsyncIterator[str]:
        text = _compose_response(system, messages)
        for word in text.split(" "):
            yield word + " "
            await asyncio.sleep(0.015)
        if on_usage is not None:
            prompt = system + " ".join(m.content for m in messages)
            on_usage(
                TokenUsage(
                    model=self.name,
                    input_tokens=_estimate_tokens(prompt),
                    output_tokens=_estimate_tokens(text),
                    estimated=True,
                )
            )

    async def extract_preferences(
        self,
        message: str,
        current: PreferenceExtraction,
        on_usage: UsageSink | None = None,
    ) -> PreferenceExtraction:
        if on_usage is not None:
            on_usage(
                TokenUsage(
                    model=self.name,
                    input_tokens=_estimate_tokens(message),
                    output_tokens=0,
                    estimated=True,
                )
            )
        data = current.model_dump()

        budget, period = _extract_budget(message)
        if budget is not None:
            data["budget_max"] = budget
        if period is not None:
            data["budget_period"] = period

        room_type = _match_first(message, _ROOM_TYPES)
        if room_type is not None:
            data["room_type"] = room_type

        month = _extract_month(message)
        if month is not None:
            data["move_in_month"] = month

        duration = _extract_duration(message)
        if duration is not None:
            data["duration_months"] = duration

        occupants = _extract_occupants(message)
        if occupants is not None:
            data["occupants"] = occupants

        new_facilities = _collect(message, _FACILITY_KEYWORDS)
        if new_facilities:
            data["facilities"] = sorted(set(data.get("facilities") or []) | set(new_facilities))

        new_lifestyle = _collect(message, _LIFESTYLE_KEYWORDS)
        if new_lifestyle:
            data["lifestyle"] = sorted(set(data.get("lifestyle") or []) | set(new_lifestyle))

        return PreferenceExtraction(**data)
