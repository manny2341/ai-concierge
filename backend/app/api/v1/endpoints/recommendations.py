"""Direct recommendation query (for dashboard debugging + tests)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, require_tenant
from app.schemas.recommendation import (
    RecommendationRead,
    RecommendationsRequest,
    ScoreBreakdownRead,
)
from app.services.recommendations import recommend

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.post("", response_model=list[RecommendationRead])
async def get_recommendations(
    body: RecommendationsRequest,
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> list[RecommendationRead]:
    results = await recommend(
        db,
        tenant_id=ctx.tenant_id,
        prefs=body.preferences,
        limit=body.limit,
    )
    return [
        RecommendationRead(
            room_id=r.room_id,
            room_name=r.room_name,
            property_id=r.property_id,
            property_name=r.property_name,
            price_amount=r.price_amount,
            price_currency=r.price_currency,
            price_period=r.price_period,
            hero_image_url=r.hero_image_url,
            top_facility_labels=r.top_facility_labels,
            breakdown=ScoreBreakdownRead(**r.breakdown.to_dict()),
            assessed_factors=r.assessed_factors,
            reasoning=r.reasoning,
        )
        for r in results
    ]
