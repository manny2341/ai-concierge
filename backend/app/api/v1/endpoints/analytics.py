"""Read-only analytics endpoints. Tenant-scoped via RLS."""

from __future__ import annotations

import csv
from dataclasses import asdict
from datetime import UTC, datetime
from io import StringIO

from fastapi import APIRouter, Depends, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, require_tenant
from app.schemas.analytics import AnalyticsOverviewRead
from app.services.analytics import get_overview

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=AnalyticsOverviewRead)
async def overview(
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> AnalyticsOverviewRead:
    data = await get_overview(db, ctx.tenant_id)
    return AnalyticsOverviewRead(**asdict(data))


@router.get("/pilot-report.csv")
async def pilot_report(
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> Response:
    """Export factual workspace metrics for a pilot review.

    The report deliberately contains no guest PII and makes no performance
    claims beyond the events recorded by this workspace.
    """

    data = await get_overview(db, ctx.tenant_id)
    tenant_name = (
        await db.execute(text("SELECT name FROM tenants WHERE id = :id"), {"id": ctx.tenant_id})
    ).scalar_one()
    generated_at = datetime.now(tz=UTC)
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["AI Concierge pilot report", tenant_name])
    writer.writerow(["Generated at", generated_at.isoformat()])
    writer.writerow([])
    writer.writerow(["Metric", "Value"])
    for label, value in (
        ("Conversations", data.conversations),
        ("Conversations in last 7 days", data.conversations_last_7d),
        ("Room recommendations shown", data.recommendations),
        ("Viewings requested", data.viewings_total),
        ("Viewings confirmed", data.viewings_confirmed),
        ("Viewing request rate (%)", f"{data.viewing_request_rate:.1f}"),
        ("Viewing confirmation rate (%)", f"{data.viewing_confirmation_rate:.1f}"),
        ("Human handoffs requested", data.human_handoffs_total),
        ("Human handoffs awaiting reply", data.human_handoffs_pending),
        (
            "Average first AI response (seconds)",
            (
                f"{data.avg_first_response_seconds:.2f}"
                if data.avg_first_response_seconds is not None
                else "No data"
            ),
        ),
    ):
        writer.writerow([label, value])

    filename = f"ai-concierge-pilot-{generated_at.date().isoformat()}.csv"
    return Response(
        output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
