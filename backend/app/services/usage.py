"""Per-tenant LLM token accounting, spend cap and kill switch.

The risk register names LLM cost overrun as the top risk, with "per-tenant
token cap; kill switch; alert at 80%" as the mitigation. This implements it.

Shape of the control:

* **Kill switch** — ``LLM_ENABLED=false`` stops every call for every tenant at
  once, no redeploy of anything else needed. ``tenants.llm_enabled`` does the
  same for one tenant.
* **Cap** — ``LLM_MONTHLY_TOKEN_CAP`` (0 = unlimited) applies to the sum of
  input and output tokens in the current calendar month.
  ``tenants.llm_monthly_token_cap`` overrides it per tenant.
* **Alert** — crossing ``LLM_BUDGET_WARN_RATIO`` of the cap logs a warning
  event, so whatever ships logs can alert on it.

The check runs *before* a call and the record *after*, which means a single
request can cross the cap rather than being cut off mid-stream. That is
deliberate: killing a guest's reply halfway through reads as a broken product,
and one request's overshoot is bounded by max_tokens.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.session import AsyncSessionLocal
from app.logging_config import get_logger
from app.services.llm.base import TokenUsage

_log = get_logger("usage")


class LLMDisabledError(Exception):
    """LLM calls are switched off, globally or for this tenant."""


class LLMBudgetExceededError(Exception):
    """This tenant has used its monthly token allowance."""

    def __init__(self, used: int, cap: int) -> None:
        super().__init__(f"monthly LLM token cap reached: {used} of {cap}")
        self.used = used
        self.cap = cap


@dataclass
class TenantBudget:
    tenant_id: UUID
    enabled: bool
    cap: int  # 0 means unlimited
    used: int

    @property
    def unlimited(self) -> bool:
        return self.cap <= 0

    @property
    def remaining(self) -> int | None:
        return None if self.unlimited else max(0, self.cap - self.used)

    @property
    def ratio(self) -> float | None:
        return None if self.unlimited else self.used / self.cap


def period_start(on: date | None = None) -> date:
    """First day of the calendar month the usage is attributed to."""
    d = on or date.today()
    return d.replace(day=1)


async def _set_tenant(session: AsyncSession, tenant_id: UUID) -> None:
    await session.execute(
        text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
        {"setting_value": str(tenant_id)},
    )


async def load_budget(session: AsyncSession, tenant_id: UUID) -> TenantBudget:
    """Current month's usage and the effective limits for one tenant."""
    settings = get_settings()

    row = (
        (
            await session.execute(
                text("SELECT llm_enabled, llm_monthly_token_cap FROM tenants WHERE id = :t"),
                {"t": str(tenant_id)},
            )
        )
        .mappings()
        .one_or_none()
    )
    # A tenant row invisible under RLS is treated as disabled rather than
    # unlimited — failing closed is the safer default for a spend control.
    if row is None:
        return TenantBudget(tenant_id=tenant_id, enabled=False, cap=0, used=0)

    tenant_cap = row["llm_monthly_token_cap"]
    cap = int(tenant_cap) if tenant_cap is not None else settings.llm_monthly_token_cap

    used_row = (
        (
            await session.execute(
                text(
                    "SELECT COALESCE(SUM(input_tokens + output_tokens), 0) AS used "
                    "FROM llm_usage WHERE tenant_id = :t AND period_start = :p"
                ),
                {"t": str(tenant_id), "p": period_start()},
            )
        )
        .mappings()
        .one()
    )

    return TenantBudget(
        tenant_id=tenant_id,
        enabled=bool(row["llm_enabled"]) and settings.llm_enabled,
        cap=cap,
        used=int(used_row["used"]),
    )


async def assert_can_call_llm(tenant_id: UUID) -> TenantBudget:
    """Gate an LLM call. Raises if switched off or over the cap.

    Opens its own session so callers in the middle of a streaming response do
    not have to thread one through.
    """
    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        budget = await load_budget(session, tenant_id)

    if not budget.enabled:
        _log.warning("llm.disabled", tenant_id=str(tenant_id))
        raise LLMDisabledError("LLM calls are disabled")

    if not budget.unlimited and budget.used >= budget.cap:
        _log.warning(
            "llm.budget_exceeded",
            tenant_id=str(tenant_id),
            used=budget.used,
            cap=budget.cap,
        )
        raise LLMBudgetExceededError(used=budget.used, cap=budget.cap)

    return budget


async def record_usage(tenant_id: UUID, usage: TokenUsage) -> None:
    """Add one call's tokens to the tenant's monthly rollup.

    Never raises: accounting must not take down a reply that has already been
    streamed to a guest. A failure here is logged and loses that increment.
    """
    if usage.total <= 0:
        return
    try:
        async with AsyncSessionLocal() as session:
            await _set_tenant(session, tenant_id)
            await session.execute(
                text("""
                    INSERT INTO llm_usage (
                        tenant_id, period_start, model,
                        input_tokens, output_tokens, request_count
                    )
                    VALUES (:t, :p, :m, :inp, :out, 1)
                    ON CONFLICT (tenant_id, period_start, model) DO UPDATE SET
                        input_tokens  = llm_usage.input_tokens  + EXCLUDED.input_tokens,
                        output_tokens = llm_usage.output_tokens + EXCLUDED.output_tokens,
                        request_count = llm_usage.request_count + 1,
                        updated_at    = now()
                """),
                {
                    "t": str(tenant_id),
                    "p": period_start(),
                    "m": usage.model,
                    "inp": usage.input_tokens,
                    "out": usage.output_tokens,
                },
            )
            budget = await load_budget(session, tenant_id)
            await session.commit()
    except Exception as e:  # pragma: no cover - defensive
        _log.error("usage.record_failed", tenant_id=str(tenant_id), error=str(e))
        return

    _maybe_warn(budget)


def _maybe_warn(budget: TenantBudget) -> None:
    """Emit the 80% alert the risk register asks for."""
    ratio = budget.ratio
    if ratio is None:
        return
    threshold = get_settings().llm_budget_warn_ratio
    if ratio >= 1.0:
        _log.warning(
            "llm.budget_exhausted",
            tenant_id=str(budget.tenant_id),
            used=budget.used,
            cap=budget.cap,
        )
    elif ratio >= threshold:
        _log.warning(
            "llm.budget_warning",
            tenant_id=str(budget.tenant_id),
            used=budget.used,
            cap=budget.cap,
            ratio=round(ratio, 3),
        )
