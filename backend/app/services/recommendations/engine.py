"""Recommendation orchestrator.

Given a preferences dict and an RLS-scoped session, returns the top-K rooms
with score breakdown + reasoning. Optionally persists results to the
``recommendations`` table so the dashboard can attribute conversions later.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.recommendations.reasoning import build_reasoning
from app.services.recommendations.scoring import (
    DEFAULT_WEIGHTS,
    ScoreBreakdown,
    score_room,
)
from app.services.storage import get_storage


@dataclass
class ScoredRoom:
    room_id: UUID
    room_name: str
    property_id: UUID
    property_name: str
    price_amount: str
    price_currency: str
    price_period: str
    hero_image_url: str | None
    top_facility_labels: list[str]
    breakdown: ScoreBreakdown
    assessed_factors: list[str]
    reasoning: str


def _assessed_factors(prefs: dict[str, Any]) -> list[str]:
    """Return only the criteria the guest actually supplied."""
    factors: list[str] = []
    if prefs.get("budget_max") is not None:
        factors.append("budget")
    if prefs.get("room_type"):
        factors.append("room_type")
    if prefs.get("facilities"):
        factors.append("facilities")
    if prefs.get("location"):
        factors.append("location")
    if prefs.get("move_in_month"):
        factors.append("availability")
    if prefs.get("lifestyle"):
        factors.append("lifestyle")
    return factors


async def _get_tenant_weights(db: AsyncSession, tenant_id: UUID) -> dict[str, float]:
    row = (
        (
            await db.execute(
                text("SELECT weights FROM tenant_scoring_config WHERE tenant_id = :tid"),
                {"tid": str(tenant_id)},
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        return dict(DEFAULT_WEIGHTS)
    weights = row["weights"] or {}
    if isinstance(weights, str):
        weights = json.loads(weights)
    return {k: float(weights.get(k, DEFAULT_WEIGHTS[k])) for k in DEFAULT_WEIGHTS}


# Below this many candidates, the prefilter is re-run without its budget ceiling.
# The risk register's cold-start mitigation: a pilot tenant with sparse inventory,
# or a guest whose stated budget is under every room's price, would otherwise be
# shown nothing at all — which reads as a broken product rather than a tight
# budget. The scorer still ranks on budget fit, so over-budget rooms surface
# last and carry a low score.
MIN_CANDIDATES = 3


async def _hard_filter_candidates(
    db: AsyncSession, prefs: dict[str, Any], *, ignore_budget: bool = False
) -> list[dict[str, Any]]:
    """Cheap SQL prefilter — cuts obvious mismatches.

    Deliberately generous: we let the Python scorer do the fine-grained work
    so tiny data-quality issues (missing facilities, exotic room types) don't
    silently exclude candidates.
    """
    budget_ceiling = None
    if prefs.get("budget_max") and not ignore_budget:
        budget_ceiling = float(prefs["budget_max"]) * 1.3

    rows = (
        (
            await db.execute(
                text("""
                SELECT
                    r.id, r.name, r.room_type, r.price_amount, r.price_currency,
                    r.price_period, r.available_from, r.available_until,
                    r.description, r.images, r.floor,
                    p.id AS property_id, p.name AS property_name, p.city AS property_city,
                    p.hero_image_url AS property_hero_url
                FROM rooms r
                JOIN properties p ON p.id = r.property_id
                WHERE r.deleted_at IS NULL
                  AND p.deleted_at IS NULL
                  AND r.is_available = true
                  AND (
                      CAST(:budget AS numeric) IS NULL
                      OR r.price_amount <= CAST(:budget AS numeric)
                  )
                """),
                {"budget": budget_ceiling},
            )
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


async def _load_room_facilities(
    db: AsyncSession, room_ids: list[UUID]
) -> dict[UUID, tuple[set[str], list[str]]]:
    """Return ``{room_id: (keys_set, labels_list)}``. Labels preserve DB order."""
    if not room_ids:
        return {}
    rows = (
        (
            await db.execute(
                text("""
                SELECT rf.room_id, f.key, f.label, f.category
                FROM room_facilities rf
                JOIN facilities f ON f.id = rf.facility_id
                WHERE rf.room_id = ANY(CAST(:ids AS uuid[]))
                """),
                {"ids": "{" + ",".join(str(i) for i in room_ids) + "}"},
            )
        )
        .mappings()
        .all()
    )

    out: dict[UUID, tuple[set[str], list[str]]] = {}
    for r in rows:
        rid = r["room_id"]
        keys, labels = out.get(rid, (set(), []))
        keys.add(r["key"])
        labels.append(r["label"])
        out[rid] = (keys, labels)
    return out


def _hero_image_for(room: dict[str, Any]) -> str | None:
    imgs = room.get("images") or []
    value = str(imgs[0]) if imgs else room.get("property_hero_url")
    return get_storage().read_url(value) if value else None


async def _persist_recommendation(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    conversation_id: UUID,
    room_id: UUID,
    breakdown: ScoreBreakdown,
    reasoning: str,
) -> UUID:
    rec_id = uuid4()
    await db.execute(
        text("""
            INSERT INTO recommendations
                (id, tenant_id, conversation_id, room_id, score, score_breakdown, reasoning)
            VALUES
                (:id, :tid, :cid, :rid, :score, CAST(:bd AS jsonb), :reason)
            """),
        {
            "id": str(rec_id),
            "tid": str(tenant_id),
            "cid": str(conversation_id),
            "rid": str(room_id),
            "score": round(breakdown.total * 100, 2),
            "bd": json.dumps(breakdown.to_dict()),
            "reason": reasoning,
        },
    )
    return rec_id


async def recommend(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    prefs: dict[str, Any],
    limit: int = 3,
    conversation_id: UUID | None = None,
) -> list[ScoredRoom]:
    """Return top-`limit` rooms for `prefs`. Persists to ``recommendations``
    when ``conversation_id`` is given."""
    weights = await _get_tenant_weights(db, tenant_id)
    candidates = await _hard_filter_candidates(db, prefs)
    if len(candidates) < MIN_CANDIDATES and prefs.get("budget_max"):
        # Cold start / tight budget: relax the price ceiling rather than return
        # an empty list. Re-queried instead of merged because the relaxed query
        # is a superset of the strict one.
        candidates = await _hard_filter_candidates(db, prefs, ignore_budget=True)
    if not candidates:
        return []

    fac_map = await _load_room_facilities(db, [c["id"] for c in candidates])

    scored: list[tuple[dict[str, Any], tuple[set[str], list[str]], ScoreBreakdown]] = []
    for room in candidates:
        keys, labels = fac_map.get(room["id"], (set(), []))
        breakdown = score_room(
            room=room,
            room_facility_keys=keys,
            property_city=room.get("property_city"),
            prefs=prefs,
            weights=weights,
        )
        scored.append((room, (keys, labels), breakdown))

    scored.sort(key=lambda x: -x[2].total)
    top = scored[:limit]
    assessed_factors = _assessed_factors(prefs)

    results: list[ScoredRoom] = []
    for room, (_keys, labels), breakdown in top:
        reasoning = build_reasoning(
            room_name=room["name"],
            property_name=room.get("property_name"),
            breakdown=breakdown,
            top_facilities=labels[:3],
            assessed_factors=set(assessed_factors),
        )
        if conversation_id is not None:
            await _persist_recommendation(
                db,
                tenant_id=tenant_id,
                conversation_id=conversation_id,
                room_id=room["id"],
                breakdown=breakdown,
                reasoning=reasoning,
            )
        results.append(
            ScoredRoom(
                room_id=room["id"],
                room_name=room["name"],
                property_id=room["property_id"],
                property_name=room["property_name"],
                price_amount=str(room["price_amount"]),
                price_currency=room["price_currency"],
                price_period=room["price_period"],
                hero_image_url=_hero_image_for(room),
                top_facility_labels=labels[:5],
                breakdown=breakdown,
                assessed_factors=assessed_factors,
                reasoning=reasoning,
            )
        )
    return results
