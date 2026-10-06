from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Literal, Protocol

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str


class PreferenceExtraction(BaseModel):
    """Structured preferences elicited from the conversation so far.

    All fields are optional. The chat service merges new values into
    ``conversations.preferences`` after each user turn.
    """

    budget_max: int | None = Field(default=None, description="Max budget in GBP.")
    budget_period: Literal["week", "month", "night"] | None = None
    room_type: (
        Literal["single", "double", "studio", "en_suite", "shared", "1_bed", "2_bed", "3_bed"]
        | None
    ) = None
    location: str | None = None
    move_in_month: str | None = None
    duration_months: int | None = None
    occupants: int | None = None
    facilities: list[str] = Field(default_factory=list)
    lifestyle: list[str] = Field(default_factory=list, description="quiet, social, study, etc.")


class LLMProvider(Protocol):
    """Small interface. Anything more elaborate lives inside the impl."""

    name: str

    def stream_chat(
        self,
        *,
        system: str,
        messages: list[ChatMessage],
        max_tokens: int = 800,
    ) -> AsyncIterator[str]:
        """Yield the assistant reply as text deltas.

        Implementations are async generators, so this is a plain ``def`` returning
        an ``AsyncIterator`` — calling it hands back the iterator without an await.
        """
        ...

    async def extract_preferences(
        self, message: str, current: PreferenceExtraction
    ) -> PreferenceExtraction:
        """Merge structured signals from ``message`` into ``current``."""
        ...
