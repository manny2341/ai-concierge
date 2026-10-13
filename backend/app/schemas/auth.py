from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)
    workspace_name: str = Field(min_length=2, max_length=255)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class BootstrapRequest(BaseModel):
    """Optional profile data used when linking a hosted-auth identity."""

    full_name: str | None = Field(default=None, max_length=255)
    workspace_name: str | None = Field(default=None, min_length=2, max_length=255)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime


class UserRead(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str | None
    created_at: datetime


class AuthedUserResponse(BaseModel):
    user: UserRead
    token: TokenResponse
