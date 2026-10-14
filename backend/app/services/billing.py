"""Stripe Checkout, customer portal, and webhook reconciliation."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

import stripe

from app.config import get_settings


class BillingConfigurationError(RuntimeError):
    pass


def billing_configured() -> bool:
    settings = get_settings()
    return bool(
        settings.stripe_secret_key
        and settings.stripe_webhook_secret
        and settings.stripe_starter_price_id
        and settings.stripe_growth_price_id
        and settings.stripe_enterprise_price_id
    )


def price_id_for_plan(plan: str) -> str:
    settings = get_settings()
    value = {
        "starter": settings.stripe_starter_price_id,
        "growth": settings.stripe_growth_price_id,
        "enterprise": settings.stripe_enterprise_price_id,
    }.get(plan, "")
    if not settings.stripe_secret_key or not value:
        raise BillingConfigurationError(f"Stripe is not configured for the {plan} plan")
    return value


def plan_for_price_id(price_id: str | None) -> str | None:
    settings = get_settings()
    if price_id and price_id == settings.stripe_starter_price_id:
        return "starter"
    if price_id and price_id == settings.stripe_growth_price_id:
        return "growth"
    if price_id and price_id == settings.stripe_enterprise_price_id:
        return "enterprise"
    return None


async def create_customer(*, tenant_id: UUID, tenant_name: str, email: str) -> str:
    stripe.api_key = get_settings().stripe_secret_key

    def _call() -> Any:
        return stripe.Customer.create(
            name=tenant_name,
            email=email,
            metadata={"tenant_id": str(tenant_id)},
        )

    customer = await asyncio.to_thread(_call)
    return str(customer.id)


async def create_checkout_session(
    *, tenant_id: UUID, plan: str, customer_id: str, email: str
) -> str:
    settings = get_settings()
    stripe.api_key = settings.stripe_secret_key
    price_id = price_id_for_plan(plan)
    base = settings.frontend_url.rstrip("/")

    def _call() -> Any:
        return stripe.checkout.Session.create(
            mode="subscription",
            customer=customer_id,
            client_reference_id=str(tenant_id),
            line_items=[{"price": price_id, "quantity": 1}],
            allow_promotion_codes=True,
            success_url=f"{base}/dashboard/billing?checkout=success",
            cancel_url=f"{base}/dashboard/billing?checkout=cancelled",
            metadata={"tenant_id": str(tenant_id), "plan": plan, "email": email},
            subscription_data={"metadata": {"tenant_id": str(tenant_id), "plan": plan}},
        )

    session = await asyncio.to_thread(_call)
    if not session.url:
        raise RuntimeError("Stripe did not return a checkout URL")
    return str(session.url)


async def create_portal_session(*, customer_id: str) -> str:
    settings = get_settings()
    if not settings.stripe_secret_key:
        raise BillingConfigurationError("Stripe is not configured")
    stripe.api_key = settings.stripe_secret_key
    return_url = f"{settings.frontend_url.rstrip('/')}/dashboard/billing"

    def _call() -> Any:
        return stripe.billing_portal.Session.create(
            customer=customer_id,
            return_url=return_url,
        )

    session = await asyncio.to_thread(_call)
    return str(session.url)


def construct_webhook_event(payload: bytes, signature: str) -> dict[str, Any]:
    settings = get_settings()
    if not settings.stripe_webhook_secret:
        raise BillingConfigurationError("Stripe webhook secret is not configured")
    return cast(
        dict[str, Any],
        stripe.Webhook.construct_event(
            payload=payload,
            sig_header=signature,
            secret=settings.stripe_webhook_secret,
        ),
    )


def period_end(value: Any) -> datetime | None:
    if not value:
        return None
    return datetime.fromtimestamp(int(value), tz=UTC)
