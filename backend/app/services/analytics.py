"""Dashboard analytics — aggregation queries scoped by tenant RLS.

Everything here is read-only. All queries assume the caller has already set
``app.current_tenant_id`` (i.e. the session came from ``get_db_tenant_scoped``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.usage import load_budget


@dataclass
class FunnelStage:
    label: str
    count: int


@dataclass
class SeriesPoint:
    date: str  # YYYY-MM-DD
    count: int


@dataclass
class TopEntry:
    key: str
    label: str
    count: int


@dataclass
class LLMUsage:
    """Current month's token spend against the tenant's cap.

    Surfaced so the 80% alert is actionable — an operator who cannot see the
    number has no way to respond to the warning.
    """

    tokens_used: int
    token_cap: int  # 0 = unlimited
    enabled: bool


@dataclass
class Overview:
    conversations: int
    conversations_last_7d: int
    recommendations: int
    viewings_pending: int
    viewings_confirmed: int
    avg_recommendation_score: float | None
    funnel: list[FunnelStage] = field(default_factory=list)
    daily: list[SeriesPoint] = field(default_factory=list)
    top_facilities: list[TopEntry] = field(default_factory=list)
    top_rooms: list[TopEntry] = field(default_factory=list)
    llm_usage: LLMUsage | None = None


async def _scalar(db: AsyncSession, sql: str, params: dict[str, Any] | None = None) -> Any:
    return (await db.execute(text(sql), params or {})).scalar()


async def get_overview(db: AsyncSession, tenant_id: UUID) -> Overview:
    total_convs = await _scalar(db, "SELECT COUNT(*) FROM conversations")
    convs_7d = await _scalar(
        db,
        "SELECT COUNT(*) FROM conversations " "WHERE started_at >= now() - INTERVAL '7 days'",
    )
    total_recs = await _scalar(db, "SELECT COUNT(*) FROM recommendations")
    viewings_pending = await _scalar(
        db, "SELECT COUNT(*) FROM viewing_requests WHERE status = 'pending'"
    )
    viewings_confirmed = await _scalar(
        db, "SELECT COUNT(*) FROM viewing_requests WHERE status = 'confirmed'"
    )
    avg_score = await _scalar(db, "SELECT AVG(score) FROM recommendations")
    avg_score_f = float(avg_score) if isinstance(avg_score, Decimal) else avg_score

    # ── Funnel: chats → chats-with-recommendations → viewings → confirmed
    convs_with_recs = await _scalar(
        db,
        "SELECT COUNT(DISTINCT conversation_id) FROM recommendations",
    )
    viewings_total = await _scalar(db, "SELECT COUNT(*) FROM viewing_requests")

    funnel = [
        FunnelStage(label="Chats", count=int(total_convs or 0)),
        FunnelStage(label="Rooms shown", count=int(convs_with_recs or 0)),
        FunnelStage(label="Viewings requested", count=int(viewings_total or 0)),
        FunnelStage(label="Viewings confirmed", count=int(viewings_confirmed or 0)),
    ]

    # ── Daily conversations, last 14 days.
    rows = (await db.execute(text("""
                SELECT to_char(d::date, 'YYYY-MM-DD') AS day,
                       COUNT(c.id) AS n
                FROM generate_series(
                    (now() - INTERVAL '13 days')::date, now()::date, INTERVAL '1 day'
                ) d
                LEFT JOIN conversations c
                       ON date_trunc('day', c.started_at) = d
                GROUP BY d
                ORDER BY d
                """))).mappings().all()
    daily = [SeriesPoint(date=r["day"], count=int(r["n"] or 0)) for r in rows]

    # ── Top facilities across all conversation preferences.
    fac_rows = (await db.execute(text("""
                SELECT requested.k AS key, f.label AS label, COUNT(*) AS n
                FROM (
                    SELECT
                        LOWER(jsonb_array_elements_text(preferences->'facilities')) AS k
                    FROM conversations
                    WHERE preferences ? 'facilities'
                ) requested
                LEFT JOIN facilities f
                       ON LOWER(f.key) = requested.k AND f.tenant_id IS NULL
                GROUP BY requested.k, f.label
                ORDER BY n DESC
                LIMIT 8
                """))).mappings().all()
    top_facilities = [
        TopEntry(
            key=r["key"],
            label=r["label"] or r["key"].replace("_", " ").title(),
            count=int(r["n"] or 0),
        )
        for r in fac_rows
    ]

    # ── Top rooms recommended.
    room_rows = (await db.execute(text("""
                SELECT r.id::text AS key, r.name AS label, COUNT(*) AS n
                FROM recommendations rec
                JOIN rooms r ON r.id = rec.room_id
                GROUP BY r.id, r.name
                ORDER BY n DESC
                LIMIT 8
                """))).mappings().all()
    top_rooms = [
        TopEntry(key=r["key"], label=r["label"], count=int(r["n"] or 0)) for r in room_rows
    ]

    budget = await load_budget(db, tenant_id)

    return Overview(
        conversations=int(total_convs or 0),
        conversations_last_7d=int(convs_7d or 0),
        recommendations=int(total_recs or 0),
        viewings_pending=int(viewings_pending or 0),
        viewings_confirmed=int(viewings_confirmed or 0),
        avg_recommendation_score=avg_score_f,
        funnel=funnel,
        daily=daily,
        top_facilities=top_facilities,
        top_rooms=top_rooms,
        llm_usage=LLMUsage(
            tokens_used=budget.used,
            token_cap=budget.cap,
            enabled=budget.enabled,
        ),
    )
