"""Recommendation engine tests including the Phase 8 golden set.

The golden set seeds 12 rooms with distinctive attributes, then runs 20
(preference, expected_room_name) tuples through the engine end-to-end.
Gate: ≥ 85% of queries must return the expected room in the top 3.
"""

from __future__ import annotations

import uuid
from typing import Any

from httpx import AsyncClient

from app.services.recommendations.reasoning import build_reasoning
from app.services.recommendations.scoring import ScoreBreakdown

# ─── Test inventory ──────────────────────────────────────────────────────────


ROOMS: list[dict[str, Any]] = [
    # (name, room_type, price, city, facilities, description)
    {
        "name": "Bronze Studio A",
        "room_type": "studio",
        "price": "179",
        "facilities": ["wifi", "en_suite", "study_desk", "kitchen_private"],
        "description": "Compact studio with private kitchen and study desk.",
    },
    {
        "name": "Silver En-suite B",
        "room_type": "en_suite",
        "price": "149",
        "facilities": ["wifi", "en_suite", "study_desk", "kitchen_shared"],
        "description": "En-suite with a shared kitchen — sociable but focused.",
    },
    {
        "name": "Silent Floor Single C",
        "room_type": "single",
        "price": "129",
        "facilities": ["wifi", "study_desk", "silent_floor", "study_area"],
        "description": "Quiet single room on the silent study floor.",
    },
    {
        "name": "Gold Studio D",
        "room_type": "studio",
        "price": "219",
        "facilities": [
            "wifi",
            "high_speed_wifi",
            "en_suite",
            "study_desk",
            "kitchen_private",
            "balcony",
        ],
        "description": "Premium studio with balcony and private kitchen.",
    },
    {
        "name": "Accessible Studio E",
        "room_type": "studio",
        "price": "189",
        "facilities": ["wifi", "en_suite", "wheelchair_accessible", "kitchen_private"],
        "description": "Fully step-free studio with private kitchen.",
    },
    {
        "name": "Twin Share F",
        "room_type": "shared",
        "price": "109",
        "facilities": ["wifi", "study_desk", "kitchen_shared"],
        "description": "Twin shared room — the cheapest option.",
    },
    {
        "name": "Rooftop Studio G",
        "room_type": "studio",
        "price": "239",
        "facilities": ["wifi", "en_suite", "study_desk", "terrace", "gym", "high_speed_wifi"],
        "description": "Top-floor studio with rooftop terrace access and on-site gym.",
    },
    {
        "name": "Deluxe En-suite H",
        "room_type": "en_suite",
        "price": "189",
        "facilities": ["wifi", "en_suite", "study_desk", "gym", "kitchen_shared"],
        "description": "En-suite with on-site gym.",
    },
    {
        "name": "Standard En-suite I",
        "room_type": "en_suite",
        "price": "159",
        "facilities": ["wifi", "en_suite", "study_desk", "kitchen_shared"],
        "description": "Standard en-suite with shared kitchen.",
    },
    {
        "name": "Silent Single J",
        "room_type": "single",
        "price": "139",
        "facilities": ["wifi", "silent_floor", "study_desk", "bookable_pods"],
        "description": "Silent floor single with bookable study pods.",
    },
    {
        "name": "Two-Bed Flat K",
        "room_type": "2_bed",
        "price": "299",
        "facilities": ["wifi", "en_suite", "kitchen_private", "gym", "high_speed_wifi"],
        "description": "Two-bed flat with private kitchen and gym.",
    },
    {
        "name": "Ground Floor Studio L",
        "room_type": "studio",
        "price": "175",
        "facilities": [
            "wifi",
            "en_suite",
            "wheelchair_accessible",
            "kitchen_private",
            "study_desk",
        ],
        "description": "Ground floor step-free studio.",
    },
]


# ─── 20 golden tuples ────────────────────────────────────────────────────────
# Each: (preferences dict, expected_room_name).
# Emphasise varied dimensions — budget, room type, facilities, lifestyle.


GOLDEN: list[tuple[dict[str, Any], str]] = [
    # Budget-driven picks.
    ({"budget_max": 120, "budget_period": "week"}, "Twin Share F"),
    ({"budget_max": 130, "room_type": "single"}, "Silent Floor Single C"),
    ({"budget_max": 300, "room_type": "2_bed"}, "Two-Bed Flat K"),
    # Room-type driven.
    ({"budget_max": 200, "room_type": "studio"}, "Bronze Studio A"),
    ({"budget_max": 250, "room_type": "studio", "facilities": ["balcony"]}, "Gold Studio D"),
    (
        {"budget_max": 300, "room_type": "studio", "facilities": ["terrace", "gym"]},
        "Rooftop Studio G",
    ),
    ({"budget_max": 200, "room_type": "en_suite"}, "Silver En-suite B"),
    # Facility-driven.
    ({"budget_max": 300, "facilities": ["gym", "high_speed_wifi"]}, "Rooftop Studio G"),
    ({"budget_max": 250, "facilities": ["gym"], "room_type": "en_suite"}, "Deluxe En-suite H"),
    ({"budget_max": 200, "facilities": ["silent_floor", "study_desk"]}, "Silent Floor Single C"),
    ({"budget_max": 200, "facilities": ["bookable_pods"]}, "Silent Single J"),
    (
        {"budget_max": 200, "facilities": ["wheelchair_accessible"], "room_type": "studio"},
        "Ground Floor Studio L",
    ),
    (
        {"budget_max": 250, "facilities": ["wheelchair_accessible", "kitchen_private"]},
        "Accessible Studio E",
    ),
    # Lifestyle-driven.
    ({"budget_max": 200, "lifestyle": ["quiet", "study"]}, "Silent Floor Single C"),
    ({"budget_max": 250, "lifestyle": ["fitness"], "room_type": "en_suite"}, "Deluxe En-suite H"),
    # Multiple dimensions blended.
    (
        {"budget_max": 200, "room_type": "studio", "facilities": ["kitchen_private"]},
        "Bronze Studio A",
    ),
    (
        {"budget_max": 200, "room_type": "en_suite", "facilities": ["kitchen_shared"]},
        "Silver En-suite B",
    ),
    (
        {"budget_max": 220, "room_type": "studio", "facilities": ["balcony", "high_speed_wifi"]},
        "Gold Studio D",
    ),
    (
        {"budget_max": 190, "room_type": "studio", "facilities": ["wheelchair_accessible"]},
        "Ground Floor Studio L",
    ),
    ({"budget_max": 200, "room_type": "en_suite", "facilities": ["gym"]}, "Deluxe En-suite H"),
]


# ─── Helpers ─────────────────────────────────────────────────────────────────


async def _signup(client: AsyncClient) -> tuple[str, str, str]:
    unique = uuid.uuid4().hex[:6]
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": f"reco-{unique}@example.com",
            "password": "correct-horse-battery-staple",
            "workspace_name": f"Reco {unique}",
        },
    )
    assert r.status_code == 201
    token = r.json()["token"]["access_token"]
    tenant = await client.get(
        "/api/v1/tenants/current", headers={"Authorization": f"Bearer {token}"}
    )
    slug = tenant.json()["slug"]
    return token, slug, tenant.json()["id"]


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _seed_inventory(client: AsyncClient, token: str) -> dict[str, str]:
    """Create one property + all 12 rooms with matching facilities.
    Returns ``{room_name: room_id}``."""
    prop = await client.post(
        "/api/v1/properties",
        json={"name": "Golden House", "type": "student", "city": "Bradford"},
        headers=_h(token),
    )
    assert prop.status_code == 201
    pid = prop.json()["id"]

    fac = (await client.get("/api/v1/facilities", headers=_h(token))).json()
    fac_id_by_key = {f["key"]: f["id"] for f in fac}

    # Ensure every key referenced by ROOMS exists in the seed. Missing keys are
    # created as tenant-scoped facilities.
    from sqlalchemy import text

    from app.db.session import AsyncSessionLocal

    all_needed = {k for r in ROOMS for k in r["facilities"]}
    missing = all_needed - set(fac_id_by_key)
    if missing:
        async with AsyncSessionLocal() as session:
            # tenant setup already done by signup, but for these inserts we're
            # not touching RLS — facilities allows NULL tenant_id.
            for key in missing:
                await session.execute(
                    text(
                        "INSERT INTO facilities (tenant_id, key, label, category) "
                        "VALUES (NULL, :k, :l, 'basics')"
                    ),
                    {"k": key, "l": key.replace("_", " ").title()},
                )
            await session.commit()
        fac = (await client.get("/api/v1/facilities", headers=_h(token))).json()
        fac_id_by_key = {f["key"]: f["id"] for f in fac}

    room_ids: dict[str, str] = {}
    for r in ROOMS:
        facility_ids = [fac_id_by_key[k] for k in r["facilities"] if k in fac_id_by_key]
        body = {
            "name": r["name"],
            "room_type": r["room_type"],
            "price_amount": r["price"],
            "price_period": "week",
            "description": r["description"],
            "facility_ids": facility_ids,
        }
        resp = await client.post(f"/api/v1/properties/{pid}/rooms", json=body, headers=_h(token))
        assert resp.status_code == 201, resp.text
        room_ids[r["name"]] = resp.json()["id"]
    return room_ids


# ─── The test ────────────────────────────────────────────────────────────────


def test_reasoning_only_names_criteria_the_guest_supplied() -> None:
    reasoning = build_reasoning(
        room_name="South House Studio",
        property_name="Steady Manor",
        breakdown=ScoreBreakdown(
            budget=1.0,
            room_type=1.0,
            facilities=0.25,
            location=1.0,
            availability=1.0,
            lifestyle=1.0,
            total=0.85,
        ),
        top_facilities=[],
        assessed_factors={"budget", "facilities"},
    )

    assert "your budget" in reasoning
    assert "the facilities you named" in reasoning
    assert "the room type you asked for" not in reasoning
    assert "your move-in timing" not in reasoning


async def test_golden_set_hits_top_three(client: AsyncClient) -> None:
    token, _slug, _tid = await _signup(client)
    await _seed_inventory(client, token)

    correct = 0
    misses: list[tuple[dict[str, Any], str, list[str]]] = []

    for prefs, expected_name in GOLDEN:
        r = await client.post(
            "/api/v1/recommendations",
            json={"preferences": prefs, "limit": 3},
            headers=_h(token),
        )
        assert r.status_code == 200, r.text
        top = r.json()
        names = [row["room_name"] for row in top]
        if expected_name in names:
            correct += 1
        else:
            misses.append((prefs, expected_name, names))

    accuracy = correct / len(GOLDEN)
    print(f"\ngolden-set accuracy: {correct}/{len(GOLDEN)} = {accuracy:.0%}")
    if misses:
        print("\nMISSES:")
        for prefs, expected, got in misses:
            print(f"  prefs={prefs}\n    expected top-3 to include: {expected}\n    got: {got}")

    # Gate: ≥ 85% of the 20 tuples must return the expected room in the top 3.
    assert accuracy >= 0.85, f"golden-set accuracy {accuracy:.0%} < 85%"


async def test_recommendation_endpoint_isolates_tenants(client: AsyncClient) -> None:
    """Tenant A's inventory must be invisible to tenant B."""
    token_a, _, _ = await _signup(client)
    await _seed_inventory(client, token_a)

    token_b, _, _ = await _signup(client)
    r = await client.post(
        "/api/v1/recommendations",
        json={"preferences": {"budget_max": 200, "room_type": "studio"}, "limit": 3},
        headers=_h(token_b),
    )
    assert r.status_code == 200
    assert r.json() == [], "tenant B must not see tenant A's rooms"


async def test_scoring_config_round_trip(client: AsyncClient) -> None:
    token, _, _ = await _signup(client)

    # Default weights returned when no config set.
    default = (await client.get("/api/v1/scoring-config", headers=_h(token))).json()
    assert default["weights"]["budget"] == 0.30

    # Save custom weights.
    save = await client.put(
        "/api/v1/scoring-config",
        json={
            "weights": {
                "budget": 0.5,
                "room_type": 0.2,
                "facilities": 0.1,
                "location": 0.1,
                "availability": 0.05,
                "lifestyle": 0.05,
            }
        },
        headers=_h(token),
    )
    assert save.status_code == 200
    saved = save.json()["weights"]
    assert saved["budget"] == 0.5

    # GET reflects the update.
    reread = (await client.get("/api/v1/scoring-config", headers=_h(token))).json()
    assert reread["weights"]["budget"] == 0.5
