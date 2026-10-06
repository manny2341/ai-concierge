"""Cold-start fallback for recommendations.

The risk register's second entry: "Poor recommendations at cold start — pilot
tenant has < 20 rooms. Mitigation: fallback to 'all-match filter' list when
candidates < 3." That mitigation did not exist. The SQL prefilter capped price
at budget x 1.3 and `recommend` returned an empty list when nothing matched, so
a guest whose budget sat under every room's price — or a pilot tenant with two
rooms — was shown nothing.

Nothing is worse than a tight-budget result here: an empty widget reads as a
broken product, while an over-budget room with a visibly low score reads as an
honest answer the guest can act on.
"""

from __future__ import annotations

from typing import Any

from httpx import AsyncClient


async def _signup(client: AsyncClient, email: str) -> str:
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": "correct-horse-battery-staple",
            "full_name": "Cold Start",
            "workspace_name": "Sparse Inventory Ltd",
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["token"]["access_token"]


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _property(client: AsyncClient, token: str) -> str:
    r = await client.post(
        "/api/v1/properties",
        json={"name": "Sparse House", "type": "student", "city": "Bradford"},
        headers=_h(token),
    )
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


async def _room(client: AsyncClient, token: str, prop: str, name: str, price: str) -> str:
    r = await client.post(
        f"/api/v1/properties/{prop}/rooms",
        json={
            "name": name,
            "room_type": "studio",
            "price_amount": price,
            "price_currency": "GBP",
            "price_period": "week",
            "is_available": True,
        },
        headers=_h(token),
    )
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


async def _recommend(client: AsyncClient, token: str, prefs: dict[str, Any]) -> list[Any]:
    r = await client.post("/api/v1/recommendations", json={"preferences": prefs}, headers=_h(token))
    assert r.status_code == 200, r.text
    return list(r.json())


async def test_budget_below_every_room_still_returns_options(client: AsyncClient) -> None:
    """The headline case: nothing is in budget, so relax rather than return []."""
    token = await _signup(client, "cold-a@example.com")
    prop = await _property(client, token)
    for name, price in [("Studio A", "300"), ("Studio B", "320"), ("Studio C", "340")]:
        await _room(client, token, prop, name, price)

    # 100/week is far under the 1.3x ceiling on even the cheapest room.
    results = await _recommend(client, token, {"budget_max": 100, "budget_period": "week"})

    assert results, "a guest under every price point was shown nothing"
    assert len(results) == 3


async def test_sparse_inventory_returns_everything_available(client: AsyncClient) -> None:
    """A pilot tenant with two rooms must not be filtered down to zero."""
    token = await _signup(client, "cold-b@example.com")
    prop = await _property(client, token)
    await _room(client, token, prop, "Only Room 1", "500")
    await _room(client, token, prop, "Only Room 2", "600")

    results = await _recommend(client, token, {"budget_max": 150, "budget_period": "week"})
    assert len(results) == 2


async def test_relaxed_results_are_scored_honestly(client: AsyncClient) -> None:
    """Over-budget rooms may be shown, but must not be presented as good matches."""
    token = await _signup(client, "cold-c@example.com")
    prop = await _property(client, token)
    await _room(client, token, prop, "Way Over Budget", "900")

    results = await _recommend(client, token, {"budget_max": 100, "budget_period": "week"})
    assert len(results) == 1

    breakdown = results[0]["breakdown"]
    # The budget sub-score is the precise claim: a 9x overshoot must score near
    # zero on budget specifically, not merely dilute the total.
    assert breakdown["budget"] < 0.2, breakdown
    # Budget carries the largest default weight (0.30), so the total must fall too.
    assert breakdown["total"] < 0.7, breakdown


async def test_a_healthy_catalogue_still_respects_budget(client: AsyncClient) -> None:
    """The fallback must not fire when there are enough in-budget candidates —
    otherwise it would silently disable budget filtering for everyone."""
    token = await _signup(client, "cold-d@example.com")
    prop = await _property(client, token)
    for i, price in enumerate(["100", "110", "120", "130"]):
        await _room(client, token, prop, f"Cheap {i}", price)
    for i, price in enumerate(["900", "950"]):
        await _room(client, token, prop, f"Expensive {i}", price)

    results = await _recommend(client, token, {"budget_max": 140, "budget_period": "week"})
    names = [r["room_name"] for r in results]
    assert all("Expensive" not in n for n in names), names


async def test_no_inventory_still_returns_empty(client: AsyncClient) -> None:
    """Relaxing the filter cannot invent rooms; an empty catalogue stays empty."""
    token = await _signup(client, "cold-e@example.com")
    await _property(client, token)
    assert await _recommend(client, token, {"budget_max": 100}) == []
