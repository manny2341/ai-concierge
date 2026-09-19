"""Pure-function unit tests for scoring — no DB, no async."""

from datetime import date
from decimal import Decimal

import pytest

from app.services.recommendations.scoring import (
    DEFAULT_WEIGHTS,
    score_availability,
    score_budget,
    score_facilities,
    score_location,
    score_lifestyle,
    score_room,
    score_room_type,
)


# ─── Budget ──────────────────────────────────────────────────────────────────


def test_budget_no_pref_full_score() -> None:
    assert score_budget(Decimal("200"), None) == 1.0


def test_budget_within_budget_full() -> None:
    assert score_budget(Decimal("150"), 200) == 1.0
    assert score_budget(Decimal("200"), 200) == 1.0


def test_budget_ceiling_zero() -> None:
    # 1.3× budget is the exclusion line.
    assert score_budget(Decimal("260"), 200) == 0.0
    assert score_budget(Decimal("300"), 200) == 0.0


def test_budget_linear_decay() -> None:
    # £220 is 1/3 of the way through the £200..£260 slack region.
    s = score_budget(Decimal("220"), 200)
    assert 0.6 < s < 0.7


# ─── Room type ───────────────────────────────────────────────────────────────


def test_room_type_no_pref() -> None:
    assert score_room_type("shared", None) == 1.0


def test_room_type_exact() -> None:
    assert score_room_type("studio", "studio") == 1.0


def test_room_type_compatible() -> None:
    assert score_room_type("en_suite", "studio") == 0.7
    assert score_room_type("1_bed", "studio") == 0.7


def test_room_type_incompatible() -> None:
    assert score_room_type("shared", "studio") == 0.0


# ─── Facilities ──────────────────────────────────────────────────────────────


def test_facilities_no_request() -> None:
    assert score_facilities({"wifi", "gym"}, []) == 1.0


def test_facilities_full_match() -> None:
    assert score_facilities({"wifi", "gym", "study_desk"}, ["wifi", "gym"]) == 1.0


def test_facilities_partial() -> None:
    assert score_facilities({"wifi"}, ["wifi", "gym"]) == 0.5


def test_facilities_zero_match() -> None:
    assert score_facilities({"cinema"}, ["gym"]) == 0.0


# ─── Location ────────────────────────────────────────────────────────────────


def test_location_substring() -> None:
    assert score_location("Bradford", "bradford") == 1.0
    assert score_location("Leeds City Centre", "Leeds") == 1.0


def test_location_mismatch() -> None:
    assert score_location("Bradford", "Manchester") == 0.3


def test_location_no_pref() -> None:
    assert score_location("Anywhere", None) == 1.0


# ─── Availability ────────────────────────────────────────────────────────────


def test_availability_no_pref() -> None:
    assert score_availability(None, None, None) == 1.0


def test_availability_no_room_dates() -> None:
    assert score_availability(None, None, "September") == 0.5


def test_availability_in_window() -> None:
    # Reference in June → September of same year.
    reference = date(2026, 6, 1)
    s = score_availability(date(2026, 8, 1), date(2026, 12, 31), "September", reference)
    assert s == 1.0


def test_availability_before_window() -> None:
    reference = date(2026, 6, 1)
    s = score_availability(date(2026, 10, 1), date(2026, 12, 31), "September", reference)
    assert s == 0.0


# ─── Lifestyle ───────────────────────────────────────────────────────────────


def test_lifestyle_quiet_matches_silent_floor() -> None:
    assert score_lifestyle({"silent_floor", "study_desk"}, None, ["quiet"]) == 1.0


def test_lifestyle_social_matches_common_room() -> None:
    assert score_lifestyle({"common_room"}, None, ["social"]) == 1.0


def test_lifestyle_falls_back_to_description() -> None:
    assert score_lifestyle(set(), "quiet garden setting", ["quiet"]) == 1.0


def test_lifestyle_partial() -> None:
    s = score_lifestyle({"silent_floor"}, None, ["quiet", "social"])
    assert s == 0.5


# ─── End-to-end blend ────────────────────────────────────────────────────────


def test_score_room_uses_default_weights() -> None:
    breakdown = score_room(
        room={
            "price_amount": Decimal("150"),
            "room_type": "studio",
            "available_from": None,
            "available_until": None,
            "description": "quiet studio",
        },
        room_facility_keys={"wifi", "gym", "study_desk", "silent_floor"},
        property_city="Bradford",
        prefs={
            "budget_max": 200,
            "room_type": "studio",
            "facilities": ["wifi", "gym"],
            "location": "Bradford",
            "lifestyle": ["quiet"],
        },
    )
    assert breakdown.budget == 1.0
    assert breakdown.room_type == 1.0
    assert breakdown.facilities == 1.0
    assert breakdown.location == 1.0
    assert breakdown.lifestyle == 1.0
    # No move_in_month + no room dates → 1.0
    assert breakdown.availability == 1.0
    assert breakdown.total == pytest.approx(1.0)


def test_score_room_penalises_bad_match() -> None:
    breakdown = score_room(
        room={
            "price_amount": Decimal("500"),  # blows budget
            "room_type": "shared",  # incompatible with studio
            "available_from": None,
            "available_until": None,
            "description": None,
        },
        room_facility_keys=set(),
        property_city="Bradford",
        prefs={
            "budget_max": 200,
            "room_type": "studio",
            "facilities": ["wifi", "gym"],
            "location": "Leeds",
        },
    )
    # 0 budget + 0 room type + 0 facilities + 0.3 location — dominates the total.
    assert breakdown.total < 0.2


def test_default_weights_sum_to_one() -> None:
    assert sum(DEFAULT_WEIGHTS.values()) == pytest.approx(1.0)
