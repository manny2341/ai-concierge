"""LLM provider abstraction.

Selection:
  * MockLLM (default) — no external calls, deterministic. Good for tests and
    the dev demo when no key is configured.
  * AnthropicProvider — used when ANTHROPIC_API_KEY is set.
"""

from __future__ import annotations

from app.config import get_settings
from app.services.llm.base import ChatMessage, LLMProvider, PreferenceExtraction
from app.services.llm.mock import MockLLM

_provider: LLMProvider | None = None


def get_llm() -> LLMProvider:
    global _provider
    if _provider is not None:
        return _provider

    settings = get_settings()
    if settings.anthropic_api_key and settings.llm_provider == "anthropic":
        from app.services.llm.anthropic_provider import AnthropicProvider

        _provider = AnthropicProvider(
            api_key=settings.anthropic_api_key,
            chat_model=settings.chat_model,
            classifier_model=settings.classifier_model,
        )
    else:
        _provider = MockLLM()
    return _provider


__all__ = ["ChatMessage", "LLMProvider", "MockLLM", "PreferenceExtraction", "get_llm"]
