"""Versioned system prompts for the guest-facing AI concierge.

Bump the VERSION when the prompt changes so we can trace which prompt any
persisted message was generated with.
"""

from __future__ import annotations

from app.services.llm.base import PreferenceExtraction

VERSION = "concierge/2026-07-16-a"


BASE_INSTRUCTIONS = """
You are an AI concierge for {tenant_name}. Speak in a warm but efficient tone.

Rules that never bend:
1. Only cite facts that appear inside <retrieved_context>. If the answer isn't there,
   say you'll check with the team — never invent policies, prices, or availability.
2. Never share a guest's contact details or preferences with anyone else.
3. When you have enough information about the guest's preferences, offer to
   present matching rooms. Do NOT push rooms before you understand what they want.

Preference elicitation order (ask one at a time, don't interrogate):
  budget → room type → move-in date → duration → must-have facilities → any dealbreakers.

If the guest asks a policy question at any time, answer using <retrieved_context>
before returning to preferences.
""".strip()


def _preferences_summary(prefs: PreferenceExtraction) -> str:
    parts: list[str] = []
    if prefs.budget_max is not None:
        period = prefs.budget_period or "period"
        parts.append(f"budget ≤ £{prefs.budget_max}/{period}")
    if prefs.room_type:
        parts.append(f"room type: {prefs.room_type}")
    if prefs.location:
        parts.append(f"location: {prefs.location}")
    if prefs.move_in_month:
        parts.append(f"move-in: {prefs.move_in_month}")
    if prefs.duration_months:
        parts.append(f"duration: {prefs.duration_months} months")
    if prefs.occupants:
        parts.append(f"occupants: {prefs.occupants}")
    if prefs.facilities:
        parts.append(f"facilities: {', '.join(prefs.facilities)}")
    if prefs.lifestyle:
        parts.append(f"lifestyle: {', '.join(prefs.lifestyle)}")
    return "; ".join(parts) or "(none captured yet)"


def _next_missing(prefs: PreferenceExtraction) -> str:
    if prefs.budget_max is None:
        return "budget_max"
    if prefs.room_type is None:
        return "room_type"
    if prefs.move_in_month is None:
        return "move_in_month"
    if prefs.duration_months is None:
        return "duration_months"
    if not prefs.facilities:
        return "facilities"
    return ""


def _preferences_complete(prefs: PreferenceExtraction) -> bool:
    return _next_missing(prefs) == ""


def build_system_prompt(
    *,
    tenant_name: str,
    prefs: PreferenceExtraction,
    retrieved_chunks: list[str],
) -> str:
    context = "\n\n".join(retrieved_chunks) if retrieved_chunks else "(no relevant documents found)"
    return "\n\n".join(
        [
            BASE_INSTRUCTIONS.format(tenant_name=tenant_name),
            f"<preferences_so_far>{_preferences_summary(prefs)}</preferences_so_far>",
            f"<preferences_complete>{str(_preferences_complete(prefs)).lower()}</preferences_complete>",
            f"<next_missing>{_next_missing(prefs)}</next_missing>",
            f"<retrieved_context>\n{context}\n</retrieved_context>",
            f"<prompt_version>{VERSION}</prompt_version>",
        ]
    )
