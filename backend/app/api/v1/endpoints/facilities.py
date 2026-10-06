"""Facility catalog — global entries + this tenant's custom entries."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, require_tenant
from app.db.models import Facility
from app.schemas.facility import FacilityRead

router = APIRouter(prefix="/facilities", tags=["facilities"])


@router.get("", response_model=list[FacilityRead])
async def list_facilities(
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> list[FacilityRead]:
    rows = (
        (
            await db.execute(
                select(Facility)
                .where(or_(Facility.tenant_id.is_(None), Facility.tenant_id == ctx.tenant_id))
                .order_by(Facility.category.nulls_last(), Facility.label)
            )
        )
        .scalars()
        .all()
    )
    return [
        FacilityRead(
            id=f.id,
            tenant_id=f.tenant_id,
            key=f.key,
            label=f.label,
            category=f.category,
            icon=f.icon,
        )
        for f in rows
    ]
