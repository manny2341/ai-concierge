"""Read-only analytics endpoints. Tenant-scoped via RLS."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends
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
