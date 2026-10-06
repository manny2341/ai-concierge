"""Tenant scoring config (weight sliders in the dashboard)."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, require_role, require_tenant
from app.schemas.recommendation import ScoringConfigRead, ScoringConfigUpdate
from app.services.audit import write_audit
from app.services.recommendations.scoring import DEFAULT_WEIGHTS

router = APIRouter(prefix="/scoring-config", tags=["scoring-config"])


@router.get("", response_model=ScoringConfigRead)
async def get_scoring_config(
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> ScoringConfigRead:
    row = (
        (
            await db.execute(
                text("SELECT weights FROM tenant_scoring_config WHERE tenant_id = :t"),
                {"t": str(ctx.tenant_id)},
            )
        )
        .mappings()
        .one_or_none()
    )
    weights = row["weights"] if row else DEFAULT_WEIGHTS
    if isinstance(weights, str):
        weights = json.loads(weights)
    return ScoringConfigRead(weights=weights or DEFAULT_WEIGHTS)


@router.put("", response_model=ScoringConfigRead)
async def update_scoring_config(
    body: ScoringConfigUpdate,
    ctx: TenantContext = Depends(require_role("owner", "manager")),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> ScoringConfigRead:
    if set(body.weights.keys()) != set(DEFAULT_WEIGHTS.keys()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"weights must contain keys: {sorted(DEFAULT_WEIGHTS)}",
        )
    if any(v < 0 for v in body.weights.values()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="weights cannot be negative",
        )

    # Normalise to sum 1.0 — the frontend already tries to but tolerate slop.
    total = sum(body.weights.values()) or 1.0
    normalised = {k: round(v / total, 4) for k, v in body.weights.items()}

    await db.execute(
        text("""
            INSERT INTO tenant_scoring_config (tenant_id, weights)
            VALUES (:t, CAST(:w AS jsonb))
            ON CONFLICT (tenant_id) DO UPDATE SET weights = EXCLUDED.weights
            """),
        {"t": str(ctx.tenant_id), "w": json.dumps(normalised)},
    )
    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="scoring_config.update",
        entity_type="tenant_scoring_config",
        entity_id=ctx.tenant_id,
        diff={"weights": normalised},
    )
    await db.commit()
    return ScoringConfigRead(weights=normalised)
