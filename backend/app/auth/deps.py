"""FastAPI dependencies for auth + tenancy.

Usage in an endpoint:

    @router.get("/rooms")
    async def list_rooms(
        ctx: TenantContext = Depends(require_tenant),
        db: AsyncSession = Depends(get_db_tenant_scoped),
    ) -> list[RoomRead]:
        ...
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import TokenClaims, verify_token
from app.db.models import User, UserTenant
from app.db.session import AsyncSessionLocal


@dataclass
class AuthedUser:
    id: UUID
    email: str
    claims: TokenClaims


@dataclass
class TenantContext:
    tenant_id: UUID
    role: str
    user: AuthedUser


async def get_token_claims(
    authorization: str | None = Header(default=None),
) -> TokenClaims:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = authorization.split(" ", 1)[1].strip()
    try:
        return verify_token(token)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"invalid token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


async def get_current_user(
    claims: TokenClaims = Depends(get_token_claims),
) -> AuthedUser:
    """Resolve the JWT subject to a User row."""
    try:
        subject_id = UUID(claims.sub)
    except ValueError:
        subject_id = None

    async with AsyncSessionLocal() as session:
        predicates = [User.email == claims.email]
        if subject_id is not None:
            predicates.insert(0, User.supabase_user_id == subject_id)
        stmt = select(User).where(or_(*predicates))
        user = (await session.execute(stmt)).scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="user not found",
        )
    return AuthedUser(id=user.id, email=user.email, claims=claims)


async def require_tenant(
    user: AuthedUser = Depends(get_current_user),
    x_tenant_slug: str | None = Header(default=None, alias="X-Tenant-Slug"),
) -> TenantContext:
    """Resolve which tenant the caller is acting in and their role.

    Selection order:
      1. `X-Tenant-Slug` header, if present.
      2. The user's single membership, if they have exactly one.
      3. 400 otherwise (frontend must prompt user to pick a workspace).
    """
    async with AsyncSessionLocal() as session:
        base = (
            select(UserTenant.tenant_id, UserTenant.role)
            .join_from(UserTenant, User, UserTenant.user_id == User.id)
            .where(User.id == user.id)
        )
        if x_tenant_slug:
            from app.db.models import Tenant

            base = base.join(Tenant, Tenant.id == UserTenant.tenant_id).where(
                Tenant.slug == x_tenant_slug
            )
        rows = (await session.execute(base)).all()

    if not rows:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "no tenant membership for the given slug"
                if x_tenant_slug
                else "user has no tenant memberships"
            ),
        )
    if len(rows) > 1 and not x_tenant_slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="multiple memberships — send X-Tenant-Slug header",
        )
    tenant_id, role = rows[0]
    return TenantContext(tenant_id=tenant_id, role=role, user=user)


async def get_db_tenant_scoped(
    ctx: TenantContext = Depends(require_tenant),
) -> AsyncIterator[AsyncSession]:
    """Session where RLS is scoped to the caller's tenant. Use this for any query
    against a tenant-scoped table so RLS enforcement is automatic."""
    async with AsyncSessionLocal() as session:
        await session.execute(
            text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
            {"setting_value": str(ctx.tenant_id)},
        )
        try:
            yield session
        finally:
            await session.close()


def require_role(*allowed: str) -> Callable[..., Awaitable[TenantContext]]:
    """Dependency factory: gate an endpoint by role."""

    async def _check(ctx: TenantContext = Depends(require_tenant)) -> TenantContext:
        if ctx.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"role '{ctx.role}' not allowed (need one of: {', '.join(allowed)})",
            )
        return ctx

    return _check
