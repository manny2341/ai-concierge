"""Real Anthropic-backed provider. Enabled when ANTHROPIC_API_KEY is set.

Kept intentionally simple — uses the streaming Messages API for chat, and a
one-shot classification call (Haiku by default) for preference extraction.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

from anthropic import AsyncAnthropic
from anthropic.types import MessageParam, TextBlock

from app.services.llm.base import ChatMessage, PreferenceExtraction

_PREF_SCHEMA_HINT = """
Return a compact JSON object with any of these fields you can confidently extract:
  budget_max (int, GBP), budget_period ("week"|"month"|"night"),
  room_type ("single"|"double"|"studio"|"en_suite"|"shared"|"1_bed"|"2_bed"|"3_bed"),
  location (str), move_in_month (str),
  duration_months (int), occupants (int),
  facilities (list of short keys like "gym","wifi","study_desk"),
  lifestyle (list of short keys like "quiet","social","study")
Only include keys you're confident about. Omit unknowns. Do not invent.
""".strip()


class AnthropicProvider:
    def __init__(self, *, api_key: str, chat_model: str, classifier_model: str) -> None:
        self._client = AsyncAnthropic(api_key=api_key)
        self._chat_model = chat_model
        self._classifier_model = classifier_model
        self.name = f"anthropic:{chat_model}"

    async def stream_chat(
        self,
        *,
        system: str,
        messages: list[ChatMessage],
        max_tokens: int = 800,
    ) -> AsyncIterator[str]:
        api_messages: list[MessageParam] = [
            {"role": m.role, "content": m.content} for m in messages if m.role != "system"
        ]
        async with self._client.messages.stream(
            model=self._chat_model,
            max_tokens=max_tokens,
            system=system,
            messages=api_messages,
        ) as stream:
            async for text in stream.text_stream:
                yield text

    async def extract_preferences(
        self, message: str, current: PreferenceExtraction
    ) -> PreferenceExtraction:
        system = (
            "You extract structured preferences from a short prospect message. "
            f"{_PREF_SCHEMA_HINT}"
        )
        resp = await self._client.messages.create(
            model=self._classifier_model,
            max_tokens=400,
            system=system,
            messages=[
                {
                    "role": "user",
                    "content": (
                        f"Current preferences (JSON):\n{current.model_dump_json()}\n\n"
                        f"New user message:\n{message}\n\n"
                        "Return only the merged JSON object."
                    ),
                }
            ],
        )
        # A response may lead with a non-text block (thinking, tool use). Take the
        # first actual text block rather than assuming content[0] is one — otherwise
        # preference extraction silently gives up whenever it doesn't.
        text_blocks = [b.text for b in resp.content if isinstance(b, TextBlock)]
        if not text_blocks:
            return current
        try:
            # Guard against ```json ... ``` fences the model sometimes wraps in.
            raw = (
                text_blocks[0]
                .strip()
                .removeprefix("```json")
                .removeprefix("```")
                .removesuffix("```")
                .strip()
            )
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return current
        return PreferenceExtraction(**{**current.model_dump(), **parsed})
