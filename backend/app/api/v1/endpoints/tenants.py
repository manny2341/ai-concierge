"""Tenant + membership endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.auth.deps import TenantContext, require_tenant
from app.db.models import Tenant, User, UserTenant
from app.db.session import AsyncSessionLocal
from app.schemas.tenant import MemberRead, TenantRead

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.get("/current", response_model=TenantRead)
async def get_current(ctx: TenantContext = Depends(require_tenant)) -> TenantRead:
    """Return the tenant the caller is currently acting in."""
    # Use a separate un-scoped session — tenants table has no RLS.
    async with AsyncSessionLocal() as session:
        tenant = (
            await session.execute(select(Tenant).where(Tenant.id == ctx.tenant_id))
        ).scalar_one()
    return TenantRead(
        id=tenant.id,
        slug=tenant.slug,
        name=tenant.name,
        plan=tenant.plan,
        subscription_status=tenant.subscription_status,
        subscription_current_period_end=tenant.subscription_current_period_end,
        created_at=tenant.created_at,
    )


@router.get("/current/members", response_model=list[MemberRead])
async def list_members(
    ctx: TenantContext = Depends(require_tenant),
) -> list[MemberRead]:
    async with AsyncSessionLocal() as session:
        rows = (
            await session.execute(
                select(User, UserTenant)
                .join(UserTenant, UserTenant.user_id == User.id)
                .where(UserTenant.tenant_id == ctx.tenant_id)
                .order_by(UserTenant.joined_at)
            )
        ).all()

    return [
        MemberRead(
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=membership.role,
            joined_at=membership.joined_at,
        )
        for user, membership in rows
    ]
