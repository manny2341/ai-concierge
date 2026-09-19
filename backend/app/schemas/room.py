from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class RoomBase(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    room_type: str = Field(
        pattern="^(single|double|studio|en_suite|shared|1_bed|2_bed|3_bed)$"
    )
    price_amount: Decimal = Field(gt=0)
    price_currency: str = Field(default="GBP", min_length=3, max_length=3)
    price_period: str = Field(pattern="^(week|month|night)$")
    available_from: date | None = None
    available_until: date | None = None
    is_available: bool = True
    size_sqm: Decimal | None = Field(default=None, gt=0)
    floor: int | None = None
    description: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RoomCreate(RoomBase):
    facility_ids: list[UUID] = Field(default_factory=list)


class RoomUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    room_type: str | None = Field(
        default=None, pattern="^(single|double|studio|en_suite|shared|1_bed|2_bed|3_bed)$"
    )
    price_amount: Decimal | None = Field(default=None, gt=0)
    price_currency: str | None = Field(default=None, min_length=3, max_length=3)
    price_period: str | None = Field(default=None, pattern="^(week|month|night)$")
    available_from: date | None = None
    available_until: date | None = None
    is_available: bool | None = None
    size_sqm: Decimal | None = Field(default=None, gt=0)
    floor: int | None = None
    description: str | None = None
    metadata: dict[str, Any] | None = None
    facility_ids: list[UUID] | None = None


class RoomRead(RoomBase):
    id: UUID
    tenant_id: UUID
    property_id: UUID
    images: list[str] = Field(default_factory=list)
    facility_ids: list[UUID] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
