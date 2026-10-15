from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class TenantRead(BaseModel):
    id: UUID
    slug: str
    name: str
    plan: str
    subscription_status: str
    subscription_current_period_end: datetime | None
    created_at: datetime


class WidgetInstallationRead(BaseModel):
    origin: str
    first_seen: datetime
    last_seen: datetime
    version: str


class MemberRead(BaseModel):
    user_id: UUID
    email: EmailStr
    full_name: str | None
    role: str
    joined_at: datetime


class InviteCreate(BaseModel):
    email: EmailStr
    role: str = Field(pattern="^(manager|viewer)$")


class InviteRead(BaseModel):
    id: UUID
    email: EmailStr
    role: str
    token: str
    expires_at: datetime
    accepted_at: datetime | None


class AcceptInviteRequest(BaseModel):
    token: str = Field(min_length=32, max_length=64)
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)


class AuthenticatedInviteAcceptRequest(BaseModel):
    token: str = Field(min_length=20, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)
