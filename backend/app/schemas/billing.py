from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class CheckoutRequest(BaseModel):
    plan: Literal["starter", "growth", "enterprise"]


class BillingUrl(BaseModel):
    url: str


class BillingStatus(BaseModel):
    configured: bool
    plan: str
    subscription_status: str
    current_period_end: datetime | None
    can_manage: bool
