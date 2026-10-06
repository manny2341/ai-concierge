"""Pure scoring functions.

Each ``score_*`` returns a 0.0..1.0 sub-score. ``score_room`` blends them
using tenant weights. Everything is side-effect-free so it's directly
unit-testable.

Weights and sub-score formulas follow docs/TRD.md §7.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

DEFAULT_WEIGHTS: dict[str, float] = {
    "budget": 0.30,
    "room_type": 0.20,
    "facilities": 0.20,
    "location": 0.15,
    "availability": 0.10,
    "lifestyle": 0.05,
}


# Room-type compatibility graph. Exact match = 1.0, compatible = 0.7, else 0.
_COMPATIBLE: dict[str, set[str]] = {
    "studio": {"1_bed", "en_suite"},
    "1_bed": {"studio", "en_suite"},
    "en_suite": {"studio", "1_bed", "single"},
    "single": {"en_suite", "shared"},
    "double": {"en_suite", "shared", "1_bed"},
    "shared": {"single", "double"},
    "2_bed": {"1_bed", "3_bed"},
    "3_bed": {"2_bed"},
}


# Lifestyle keys we can map onto observable facility signals.
_LIFESTYLE_FACILITY_HINTS: dict[str, set[str]] = {
    "quiet": {"silent_floor", "study_area", "study_desk", "bookable_pods", "library"},
    "study": {
        "study_desk",
        "study_area",
        "silent_floor",
        "bookable_pods",
        "high_speed_wifi",
        "library",
    },
    "social": {"cinema", "games_room", "pool_table", "common_room", "dining", "events", "cafe"},
    "fitness": {"gym", "yoga_studio", "sauna", "outdoor_space"},
    "wheelchair_accessible": {"wheelchair_accessible"},
}


@dataclass
class ScoreBreakdown:
    budget: float
    room_type: float
    facilities: float
    location: float
    availability: float
    lifestyle: float
    total: float

    def to_dict(self) -> dict[str, float]:
        return {
            "budget": round(self.budget, 3),
            "room_type": round(self.room_type, 3),
            "facilities": round(self.facilities, 3),
            "location": round(self.location, 3),
            "availability": round(self.availability, 3),
            "lifestyle": round(self.lifestyle, 3),
            "total": round(self.total, 3),
        }


# ─── Sub-scores ──────────────────────────────────────────────────────────────


def score_budget(price: Decimal, budget: int | None) -> float:
    """1.0 within budget, linear decay to 0.0 at 1.3× budget.

    A missing preference (``budget is None``) neither rewards nor penalises.
    """
    if budget is None:
        return 1.0
    p = float(price)
    b = float(budget)
    if b <= 0:
        return 0.0
    if p <= b:
        return 1.0
    ceiling = b * 1.3
    if p >= ceiling:
        return 0.0
    return max(0.0, 1.0 - (p - b) / (ceiling - b))


def score_room_type(actual: str, requested: str | None) -> float:
    if requested is None:
        return 1.0
    if actual == requested:
        return 1.0
    return 0.7 if actual in _COMPATIBLE.get(requested, set()) else 0.0


def score_facilities(room_keys: set[str], requested: list[str] | set[str]) -> float:
    """Fraction of requested facilities that the room provides."""
    req = set(requested) if requested else set()
    if not req:
        return 1.0
    matches = req & room_keys
    return len(matches) / len(req)


def score_location(room_city: str | None, requested: str | None) -> float:
    if not requested:
        return 1.0
    if not room_city:
        return 0.5
    a = requested.lower()
    b = room_city.lower()
    if a == b or a in b or b in a:
        return 1.0
    return 0.3


_MONTH_TO_NUM: dict[str, int] = {
    m: i + 1
    for i, m in enumerate(
        (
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
    )
}


def score_availability(
    available_from: date | None,
    available_until: date | None,
    move_in_month: str | None,
    reference: date | None = None,
) -> float:
    """Whether the room is available around the guest's move-in month.

    * No preference → 1.0.
    * No room dates recorded → 0.5 (neutral, since we can't verify).
    * Otherwise: pick a target date roughly at the 1st of the requested month,
      and score 1.0 if it falls in the window, 0.0 if not.
    """
    if not move_in_month:
        return 1.0
    if available_from is None and available_until is None:
        return 0.5

    m = _MONTH_TO_NUM.get(move_in_month.lower())
    if m is None:
        return 0.5

    # Pick the next occurrence of that month from `reference` (defaults to today).
    from datetime import date as _date

    ref = reference or _date.today()
    year = ref.year if m >= ref.month else ref.year + 1
    target = _date(year, m, 1)

    if available_from and target < available_from:
        return 0.0
    if available_until and target > available_until:
        return 0.0
    return 1.0


def score_lifestyle(
    room_keys: set[str],
    room_description: str | None,
    lifestyle: list[str],
) -> float:
    """Overlap between lifestyle signals and observable room properties."""
    if not lifestyle:
        return 1.0

    text = (room_description or "").lower()

    matched = 0
    for tag in lifestyle:
        hints = _LIFESTYLE_FACILITY_HINTS.get(tag.lower(), set())
        if hints & room_keys:
            matched += 1
            continue
        if tag.lower() in text:
            matched += 1
    return min(matched / len(lifestyle), 1.0)


# ─── Blender ─────────────────────────────────────────────────────────────────


def _normalise_weights(weights: dict[str, float]) -> dict[str, float]:
    total = sum(max(0.0, v) for v in weights.values())
    if total <= 0:
        return dict(DEFAULT_WEIGHTS)
    return {k: max(0.0, weights.get(k, DEFAULT_WEIGHTS[k])) / total for k in DEFAULT_WEIGHTS}


def score_room(
    *,
    room: dict[str, Any],
    room_facility_keys: set[str],
    property_city: str | None,
    prefs: dict[str, Any],
    weights: dict[str, float] | None = None,
) -> ScoreBreakdown:
    """Blend the sub-scores. ``prefs`` is a plain dict shaped like
    ``PreferenceExtraction.model_dump()`` — kept as dict here so the engine can
    pass in whatever it has without importing the LLM schema."""
    w = _normalise_weights(weights or DEFAULT_WEIGHTS)

    b = score_budget(room["price_amount"], prefs.get("budget_max"))
    rt = score_room_type(room["room_type"], prefs.get("room_type"))
    f = score_facilities(room_facility_keys, prefs.get("facilities") or [])
    loc = score_location(property_city, prefs.get("location"))
    av = score_availability(
        room.get("available_from"),
        room.get("available_until"),
        prefs.get("move_in_month"),
    )
    ls = score_lifestyle(room_facility_keys, room.get("description"), prefs.get("lifestyle") or [])

    # Only aggregate dimensions the guest actually expressed. Each sub-scorer
    # returns 1.0 for an unstated preference, which its docstring calls "neither
    # rewards nor penalises" — but inside a weighted sum a 1.0 *does* reward, and
    # it carries full weight. A guest who mentioned only a budget therefore saw
    # every room at roughly 70% even when none were affordable, because the five
    # dimensions they never mentioned each scored perfectly.
    #
    # Renormalising over the stated dimensions makes the headline number mean
    # "match on what you told us", so an over-budget room reads as the poor fit
    # it is. Sub-scores are still reported in full for the dashboard.
    stated: dict[str, float] = {}
    if prefs.get("budget_max") is not None:
        stated["budget"] = b
    if prefs.get("room_type") is not None:
        stated["room_type"] = rt
    if prefs.get("facilities"):
        stated["facilities"] = f
    if prefs.get("location"):
        stated["location"] = loc
    if prefs.get("move_in_month") is not None:
        stated["availability"] = av
    if prefs.get("lifestyle"):
        stated["lifestyle"] = ls

    if stated:
        denom = sum(w[k] for k in stated) or 1.0
        total = sum(w[k] * v for k, v in stated.items()) / denom
    else:
        # Nothing stated: there is nothing to match on, so every room ties and
        # the value cannot affect ranking. Kept at the unweighted blend rather
        # than inventing a number.
        total = (
            w["budget"] * b
            + w["room_type"] * rt
            + w["facilities"] * f
            + w["location"] * loc
            + w["availability"] * av
            + w["lifestyle"] * ls
        )
    return ScoreBreakdown(
        budget=b,
        room_type=rt,
        facilities=f,
        location=loc,
        availability=av,
        lifestyle=ls,
        total=total,
    )
