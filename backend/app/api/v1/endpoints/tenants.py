"""Tenant + membership endpoints."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select

from app.auth.deps import TenantContext, require_tenant
from app.db.models import Tenant, User, UserTenant
from app.db.session import AsyncSessionLocal
from app.schemas.tenant import MemberRead, TenantRead, WidgetInstallationRead

router = APIRouter(prefix="/tenants", tags=["tenants"])

_MAX_INSTALLATIONS = 10


def _request_origin(request: Request) -> str | None:
    """Return a normalised host origin without trusting a value in the payload."""
    value = request.headers.get("origin")
    if not value:
        referer = request.headers.get("referer")
        if referer:
            parsed_referer = urlparse(referer)
            value = f"{parsed_referer.scheme}://{parsed_referer.netloc}"
    if not value:
        return None

    parsed = urlparse(value)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or parsed.username is not None
        or parsed.password is not None
    ):
        return None
    return f"{parsed.scheme}://{parsed.netloc}"[:512]


def _installation_records(tenant: Tenant) -> list[WidgetInstallationRead]:
    raw = (tenant.settings or {}).get("widget_installations", [])
    if not isinstance(raw, list):
        return []

    records: list[WidgetInstallationRead] = []
    for item in raw:
        try:
            records.append(WidgetInstallationRead.model_validate(item))
        except (TypeError, ValueError):
            continue
    return sorted(records, key=lambda item: item.last_seen, reverse=True)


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


@router.post("/widget-installations", status_code=status.HTTP_204_NO_CONTENT)
async def report_widget_installation(request: Request) -> Response:
    """Record that a tenant's widget loaded on an external website.

    The widget sends text/plain so a third-party site can report installation
    without a CORS preflight. The website origin is always derived from trusted
    request headers, never from the JSON payload.
    """
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > 2048:
        raise HTTPException(status_code=413, detail="installation report is too large")
    raw_body = await request.body()
    if len(raw_body) > 2048:
        raise HTTPException(status_code=413, detail="installation report is too large")
    try:
        payload = json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(status_code=400, detail="invalid installation report") from None

    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="invalid installation report")
    tenant_slug = payload.get("tenant_slug")
    version = payload.get("version", "1")
    if not isinstance(tenant_slug, str) or not tenant_slug.strip() or len(tenant_slug) > 255:
        raise HTTPException(status_code=400, detail="tenant_slug is required")
    if not isinstance(version, str) or not version.strip() or len(version) > 32:
        raise HTTPException(status_code=400, detail="invalid widget version")

    source_origin = _request_origin(request)
    if not source_origin:
        raise HTTPException(status_code=400, detail="website origin is required")

    now = datetime.now(UTC).isoformat()
    async with AsyncSessionLocal() as session, session.begin():
        tenant = (
            await session.execute(
                select(Tenant)
                .where(Tenant.slug == tenant_slug.strip(), Tenant.deleted_at.is_(None))
                .with_for_update()
            )
        ).scalar_one_or_none()
        if tenant is None:
            raise HTTPException(status_code=404, detail="tenant not found")

        settings = dict(tenant.settings or {})
        existing = settings.get("widget_installations", [])
        items = (
            [dict(item) for item in existing if isinstance(item, dict)]
            if isinstance(existing, list)
            else []
        )
        matching = next((item for item in items if item.get("origin") == source_origin), None)
        if matching is None:
            items.append(
                {
                    "origin": source_origin,
                    "first_seen": now,
                    "last_seen": now,
                    "version": version.strip(),
                }
            )
        else:
            matching["last_seen"] = now
            matching["version"] = version.strip()

        items.sort(key=lambda item: str(item.get("last_seen", "")), reverse=True)
        settings["widget_installations"] = items[:_MAX_INSTALLATIONS]
        tenant.settings = settings

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/current/widget-installations", response_model=list[WidgetInstallationRead])
async def list_widget_installations(
    ctx: TenantContext = Depends(require_tenant),
) -> list[WidgetInstallationRead]:
    """List websites that recently loaded this tenant's widget."""
    async with AsyncSessionLocal() as session:
        tenant = (
            await session.execute(select(Tenant).where(Tenant.id == ctx.tenant_id))
        ).scalar_one()
    return _installation_records(tenant)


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
