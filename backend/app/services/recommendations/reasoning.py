"""Recommendation reasoning.

Deterministic templated reasoning that names whichever sub-scores dominate.
Fast, dependency-free, and passes the same interface as the LLM version so
the chat pipeline can swap providers without knowing the difference.
"""

from __future__ import annotations

from app.services.recommendations.scoring import ScoreBreakdown

_LABEL: dict[str, str] = {
    "budget": "your budget",
    "room_type": "the room type you asked for",
    "facilities": "the facilities you named",
    "location": "the area you preferred",
    "availability": "your move-in timing",
    "lifestyle": "the vibe you're after",
}


def build_reasoning(
    *,
    room_name: str,
    property_name: str | None,
    breakdown: ScoreBreakdown,
    top_facilities: list[str],
    assessed_factors: set[str] | None = None,
) -> str:
    """Return a one-line explanation citing criteria the guest actually supplied."""
    parts = [
        ("budget", breakdown.budget),
        ("room_type", breakdown.room_type),
        ("facilities", breakdown.facilities),
        ("location", breakdown.location),
        ("availability", breakdown.availability),
        ("lifestyle", breakdown.lifestyle),
    ]
    assessed = (
        assessed_factors if assessed_factors is not None else {name for name, _value in parts}
    )
    strong = [name for name, v in parts if name in assessed and v >= 0.9]
    weak = [name for name, v in parts if name in assessed and v < 0.5]

    label_room = f"{room_name}" + (f" at {property_name}" if property_name else "")

    strong_phrase = (
        ", ".join(_LABEL[n] for n in strong[:3]) if strong else "your preferences overall"
    )

    caveat = ""
    if weak:
        caveat = f" It's a slight stretch on {_LABEL[weak[0]]}."

    facility_hint = ""
    if top_facilities:
        facility_hint = f" Includes {', '.join(top_facilities[:3])}."

    percentage = round(breakdown.total * 100)
    return (
        f"{label_room} looks like a {percentage}% match — strongest on {strong_phrase}.{facility_hint}"
        f"{caveat}"
    ).strip()
