"""Auth endpoints.

Dev-mode signup + login. When SUPABASE_JWKS_URL is set, /signup + /login are
disabled — the frontend uses the Supabase SDK directly and the backend only
verifies tokens (via app.auth.deps.get_current_user).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import AuthedUser, get_current_user
from app.auth.jwt import issue_dev_token
from app.auth.password import hash_password, verify_password
from app.config import get_settings
from app.db.models import Tenant, User, UserTenant
from app.db.session import AsyncSessionLocal
from app.schemas.auth import (
    AuthedUserResponse,
    LoginRequest,
    SignupRequest,
    TokenResponse,
    UserRead,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _dev_mode_only() -> None:
    if get_settings().supabase_jwks_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="signup/login are disabled in Supabase mode — use the Supabase SDK",
        )


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "workspace"


async def _make_unique_slug(session: AsyncSession, base: str) -> str:
    slug = base
    n = 1
    while True:
        existing = (
            await session.execute(select(Tenant.id).where(Tenant.slug == slug))
        ).scalar_one_or_none()
        if existing is None:
            return slug
        n += 1
        slug = f"{base}-{n}"


def _token_response_from(user_id: str, email: str) -> TokenResponse:
    settings = get_settings()
    token = issue_dev_token(user_id=user_id, email=email)
    # Decoding to pull exp is silly — we know it. Compute directly.
    from datetime import timedelta

    exp = datetime.now(tz=timezone.utc) + timedelta(minutes=settings.dev_jwt_ttl_minutes)
    return TokenResponse(access_token=token, expires_at=exp)


@router.post("/signup", response_model=AuthedUserResponse, status_code=status.HTTP_201_CREATED)
async def signup(body: SignupRequest) -> AuthedUserResponse:
    """Create a user, provision a fresh workspace, make them the owner, issue a JWT."""
    _dev_mode_only()

    async with AsyncSessionLocal() as session:
        # Reject duplicate emails.
        existing = (
            await session.execute(select(User).where(User.email == body.email))
        ).scalar_one_or_none()
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="email already registered"
            )

        user = User(
            id=uuid4(),
            email=body.email,
            full_name=body.full_name,
            password_hash=hash_password(body.password),
        )
        session.add(user)

        slug = await _make_unique_slug(session, _slugify(body.workspace_name))
        tenant = Tenant(id=uuid4(), slug=slug, name=body.workspace_name, plan="trial")
        session.add(tenant)

        session.add(UserTenant(user_id=user.id, tenant_id=tenant.id, role="owner"))

        await session.commit()
        await session.refresh(user)

    return AuthedUserResponse(
        user=UserRead(
            id=user.id, email=user.email, full_name=user.full_name, created_at=user.created_at
        ),
        token=_token_response_from(str(user.id), user.email),
    )


@router.post("/login", response_model=AuthedUserResponse)
async def login(body: LoginRequest) -> AuthedUserResponse:
    _dev_mode_only()

    async with AsyncSessionLocal() as session:
        user = (
            await session.execute(select(User).where(User.email == body.email))
        ).scalar_one_or_none()

    if user is None or not user.password_hash or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid credentials"
        )

    return AuthedUserResponse(
        user=UserRead(
            id=user.id, email=user.email, full_name=user.full_name, created_at=user.created_at
        ),
        token=_token_response_from(str(user.id), user.email),
    )


@router.get("/me", response_model=UserRead)
async def me(user: AuthedUser = Depends(get_current_user)) -> UserRead:
    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(select(User).where(User.id == user.id))
        ).scalar_one()
    return UserRead(
        id=row.id, email=row.email, full_name=row.full_name, created_at=row.created_at
    )
