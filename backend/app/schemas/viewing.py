from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class PublicViewingRequestCreate(BaseModel):
    """Submitted from the widget after the guest clicks 'Request viewing'."""

    room_id: UUID
    preferred_datetime: datetime
    alternate_datetime: datetime | None = None
    guest_email: EmailStr
    guest_name: str | None = Field(default=None, max_length=255)
    guest_phone: str | None = Field(default=None, max_length=32)
    notes: str | None = Field(default=None, max_length=1000)


class ViewingRead(BaseModel):
    id: UUID
    room_id: UUID
    room_name: str
    property_id: UUID
    property_name: str
    guest_email: str
    guest_name: str | None
    guest_phone: str | None
    preferred_datetime: datetime
    alternate_datetime: datetime | None
    status: str
    notes: str | None
    confirmed_by: UUID | None
    confirmed_at: datetime | None
    created_at: datetime


class ViewingStatusUpdate(BaseModel):
    status: str = Field(pattern="^(confirmed|declined|cancelled|completed|no_show)$")
