from types import SimpleNamespace

from httpx import AsyncClient

from app.services import billing


async def _signup(client: AsyncClient) -> str:
    response = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": "billing-owner@example.com",
            "password": "correct-horse-battery-staple",
            "workspace_name": "Billing Test",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["token"]["access_token"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_billing_status_exposes_trial_state(client: AsyncClient) -> None:
    token = await _signup(client)
    response = await client.get("/api/v1/billing/status", headers=_headers(token))
    assert response.status_code == 200, response.text
    assert response.json() == {
        "configured": False,
        "plan": "trial",
        "subscription_status": "inactive",
        "current_period_end": None,
        "can_manage": False,
    }


async def test_checkout_fails_closed_without_stripe_credentials(client: AsyncClient) -> None:
    token = await _signup(client)
    response = await client.post(
        "/api/v1/billing/checkout",
        headers=_headers(token),
        json={"plan": "starter"},
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "Stripe billing is not configured"


async def test_webhook_requires_signature(client: AsyncClient) -> None:
    response = await client.post("/api/v1/billing/webhooks/stripe", content=b"{}")
    assert response.status_code == 400


def test_enterprise_plan_maps_to_its_stripe_price(monkeypatch) -> None:
    settings = SimpleNamespace(
        stripe_secret_key="sk_test_example",
        stripe_webhook_secret="whsec_example",
        stripe_starter_price_id="price_starter",
        stripe_growth_price_id="price_growth",
        stripe_enterprise_price_id="price_enterprise",
    )
    monkeypatch.setattr(billing, "get_settings", lambda: settings)

    assert billing.billing_configured() is True
    assert billing.price_id_for_plan("enterprise") == "price_enterprise"
    assert billing.plan_for_price_id("price_enterprise") == "enterprise"
