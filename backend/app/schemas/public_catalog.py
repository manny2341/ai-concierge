from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class PublicRoomRead(BaseModel):
    id: UUID
    property_id: UUID
    property_name: str
    property_city: str | None
    property_postcode: str | None
    property_description: str | None
    property_hero_image_url: str | None
    name: str
    room_type: str
    price_amount: Decimal
    price_currency: str
    price_period: str
    available_from: date | None
    available_until: date | None
    size_sqm: Decimal | None
    floor: int | None
    description: str | None
    images: list[str] = Field(default_factory=list)
    facility_labels: list[str] = Field(default_factory=list)


class PublicRoomCatalogRead(BaseModel):
    tenant_slug: str
    tenant_name: str
    rooms: list[PublicRoomRead] = Field(default_factory=list)
