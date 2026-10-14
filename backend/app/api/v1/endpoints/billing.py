"""Tenant subscription checkout and Stripe webhook endpoints."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import stripe
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select

from app.auth.deps import TenantContext, require_role, require_tenant
from app.db.models import Tenant
from app.db.session import AsyncSessionLocal
from app.schemas.billing import BillingStatus, BillingUrl, CheckoutRequest
from app.services.billing import (
    BillingConfigurationError,
    billing_configured,
    construct_webhook_event,
    create_checkout_session,
    create_customer,
    create_portal_session,
    period_end,
    plan_for_price_id,
)

router = APIRouter(prefix="/billing", tags=["billing"])


async def _tenant(tenant_id: UUID) -> Tenant:
    async with AsyncSessionLocal() as session:
        return (await session.execute(select(Tenant).where(Tenant.id == tenant_id))).scalar_one()


@router.get("/status", response_model=BillingStatus)
async def get_billing_status(
    ctx: TenantContext = Depends(require_tenant),
) -> BillingStatus:
    tenant = await _tenant(ctx.tenant_id)
    return BillingStatus(
        configured=billing_configured(),
        plan=tenant.plan,
        subscription_status=tenant.subscription_status,
        current_period_end=tenant.subscription_current_period_end,
        can_manage=bool(tenant.stripe_customer_id),
    )


@router.post("/checkout", response_model=BillingUrl)
async def checkout(
    body: CheckoutRequest,
    ctx: TenantContext = Depends(require_role("owner")),
) -> BillingUrl:
    if not billing_configured():
        raise HTTPException(status_code=503, detail="Stripe billing is not configured")
    async with AsyncSessionLocal() as session:
        tenant = (
            await session.execute(select(Tenant).where(Tenant.id == ctx.tenant_id))
        ).scalar_one()
        try:
            if not tenant.stripe_customer_id:
                tenant.stripe_customer_id = await create_customer(
                    tenant_id=tenant.id,
                    tenant_name=tenant.name,
                    email=ctx.user.email,
                )
                await session.commit()
            url = await create_checkout_session(
                tenant_id=tenant.id,
                plan=body.plan,
                customer_id=tenant.stripe_customer_id,
                email=ctx.user.email,
            )
        except BillingConfigurationError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except stripe.StripeError as exc:
            raise HTTPException(status_code=502, detail="Stripe checkout is unavailable") from exc
    return BillingUrl(url=url)


@router.post("/portal", response_model=BillingUrl)
async def portal(
    ctx: TenantContext = Depends(require_role("owner")),
) -> BillingUrl:
    tenant = await _tenant(ctx.tenant_id)
    if not tenant.stripe_customer_id:
        raise HTTPException(status_code=409, detail="no billing account exists yet")
    try:
        return BillingUrl(url=await create_portal_session(customer_id=tenant.stripe_customer_id))
    except BillingConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except stripe.StripeError as exc:
        raise HTTPException(status_code=502, detail="Stripe portal is unavailable") from exc


def _subscription_price_id(subscription: dict[str, Any]) -> str | None:
    items = subscription.get("items", {}).get("data", [])
    if not items:
        return None
    price_id = items[0].get("price", {}).get("id")
    return str(price_id) if price_id else None


@router.post("/webhooks/stripe", status_code=status.HTTP_200_OK)
async def stripe_webhook(
    request: Request,
    stripe_signature: str | None = Header(default=None, alias="Stripe-Signature"),
) -> dict[str, bool]:
    if not stripe_signature:
        raise HTTPException(status_code=400, detail="missing Stripe-Signature")
    payload = await request.body()
    try:
        event = construct_webhook_event(payload, stripe_signature)
    except (ValueError, stripe.SignatureVerificationError) as exc:
        raise HTTPException(status_code=400, detail="invalid Stripe signature") from exc
    except BillingConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    event_type = event.get("type")
    obj = event.get("data", {}).get("object", {})

    async with AsyncSessionLocal() as session:
        tenant: Tenant | None = None
        if event_type == "checkout.session.completed":
            metadata = obj.get("metadata", {})
            tenant_id = metadata.get("tenant_id")
            if tenant_id:
                tenant = (
                    await session.execute(select(Tenant).where(Tenant.id == UUID(tenant_id)))
                ).scalar_one_or_none()
                if tenant:
                    tenant.stripe_customer_id = str(obj.get("customer") or "") or None
                    tenant.stripe_subscription_id = str(obj.get("subscription") or "") or None
                    tenant.plan = metadata.get("plan") or tenant.plan
                    tenant.subscription_status = "active"

        elif event_type in {"customer.subscription.updated", "customer.subscription.deleted"}:
            customer_id = str(obj.get("customer") or "")
            tenant = (
                await session.execute(
                    select(Tenant).where(Tenant.stripe_customer_id == customer_id)
                )
            ).scalar_one_or_none()
            if tenant:
                tenant.stripe_subscription_id = str(obj.get("id") or "") or None
                tenant.subscription_status = str(obj.get("status") or "inactive")
                tenant.subscription_current_period_end = period_end(obj.get("current_period_end"))
                plan = plan_for_price_id(_subscription_price_id(obj))
                if event_type == "customer.subscription.deleted":
                    tenant.plan = "trial"
                elif plan:
                    tenant.plan = plan

        elif event_type == "invoice.payment_failed":
            customer_id = str(obj.get("customer") or "")
            tenant = (
                await session.execute(
                    select(Tenant).where(Tenant.stripe_customer_id == customer_id)
                )
            ).scalar_one_or_none()
            if tenant:
                tenant.subscription_status = "past_due"

        if tenant:
            await session.commit()

    return {"received": True}
