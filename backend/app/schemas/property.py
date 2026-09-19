from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class PropertyBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    type: str = Field(pattern="^(student|hotel|serviced_apt|residential)$")
    address_line1: str | None = Field(default=None, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=128)
    postcode: str | None = Field(default=None, max_length=16)
    country: str = Field(default="GB", min_length=2, max_length=2)
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    description: str | None = None
    hero_image_url: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class PropertyCreate(PropertyBase):
    pass


class PropertyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    type: str | None = Field(default=None, pattern="^(student|hotel|serviced_apt|residential)$")
    address_line1: str | None = Field(default=None, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=128)
    postcode: str | None = Field(default=None, max_length=16)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    description: str | None = None
    hero_image_url: str | None = None
    metadata: dict[str, Any] | None = None


class PropertyRead(PropertyBase):
    id: UUID
    tenant_id: UUID
    room_count: int = 0
    created_at: datetime
    updated_at: datetime
