"""Invite lifecycle: owner creates → email sent (Phase 9) → invitee accepts."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, get_token_claims, require_role
from app.auth.jwt import TokenClaims, issue_dev_token
from app.auth.password import hash_password
from app.config import get_settings
from app.db.models import Invite, User, UserTenant
from app.db.session import AsyncSessionLocal
from app.schemas.auth import AuthedUserResponse, TokenResponse, UserRead
from app.schemas.tenant import (
    AcceptInviteRequest,
    AuthenticatedInviteAcceptRequest,
    InviteCreate,
    InviteRead,
)

router = APIRouter(prefix="/invites", tags=["invites"])

INVITE_TTL_DAYS = 7


@router.post(
    "",
    response_model=InviteRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_invite(
    body: InviteCreate,
    ctx: TenantContext = Depends(require_role("owner")),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> InviteRead:
    """Owner creates an invite. Returns the token — Phase 9 wires up email delivery."""
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(tz=UTC) + timedelta(days=INVITE_TTL_DAYS)

    invite = Invite(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        email=body.email,
        role=body.role,
        invited_by=ctx.user.id,
        token=token,
        expires_at=expires_at,
    )
    db.add(invite)
    await db.commit()
    # No refresh — SET LOCAL is scoped to the pre-commit transaction, so a
    # post-commit SELECT would be filtered out by RLS. All Invite fields we
    # care about are already populated in-memory.

    return InviteRead(
        id=invite.id,
        email=invite.email,
        role=invite.role,
        token=invite.token,
        expires_at=invite.expires_at,
        accepted_at=None,
    )


@router.get("/lookup/{token}", response_model=InviteRead)
async def lookup_invite(token: str) -> InviteRead:
    """Public — used by the accept-invite page to show what workspace + role
    the invitee is being offered before they enter a password."""
    async with AsyncSessionLocal() as session:
        # Grant this session temporary rights to SELECT the invite by its token
        # (the `accept_by_token` policy from migration 0002).
        await session.execute(
            text("SELECT set_config('app.accepting_invite_token', :setting_value, true)"),
            {"setting_value": str(token)},
        )
        invite = (
            await session.execute(select(Invite).where(Invite.token == token))
        ).scalar_one_or_none()

    if invite is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="invite not found")
    if invite.accepted_at is not None:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="invite already used")
    if invite.expires_at < datetime.now(tz=UTC):
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="invite expired")

    return InviteRead(
        id=invite.id,
        email=invite.email,
        role=invite.role,
        token=invite.token,
        expires_at=invite.expires_at,
        accepted_at=invite.accepted_at,
    )


@router.post("/accept", response_model=AuthedUserResponse, status_code=status.HTTP_201_CREATED)
async def accept_invite(body: AcceptInviteRequest) -> AuthedUserResponse:
    """Consume an invite — create the user + membership, mark invite accepted, issue token."""
    settings = get_settings()
    if settings.supabase_jwks_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="use the authenticated invite endpoint in Supabase mode",
        )

    async with AsyncSessionLocal() as session:
        await session.execute(
            text("SELECT set_config('app.accepting_invite_token', :setting_value, true)"),
            {"setting_value": str(body.token)},
        )
        invite = (
            await session.execute(select(Invite).where(Invite.token == body.token))
        ).scalar_one_or_none()

        if invite is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="invite not found")
        if invite.accepted_at is not None:
            raise HTTPException(status_code=status.HTTP_410_GONE, detail="invite already used")
        if invite.expires_at < datetime.now(tz=UTC):
            raise HTTPException(status_code=status.HTTP_410_GONE, detail="invite expired")

        # Now that we know the tenant from the invite, act as that tenant so
        # subsequent RLS-checked writes (membership insert, invite UPDATE) are allowed.
        await session.execute(
            text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
            {"setting_value": str(invite.tenant_id)},
        )

        # If the invited email already has a user, add them to the tenant.
        # Otherwise create a fresh user.
        existing = (
            await session.execute(select(User).where(User.email == invite.email))
        ).scalar_one_or_none()

        if existing is None:
            user = User(
                id=uuid4(),
                email=invite.email,
                full_name=body.full_name,
                password_hash=hash_password(body.password),
            )
            session.add(user)
        else:
            user = existing

        # Idempotent membership insert.
        existing_membership = (
            await session.execute(
                select(UserTenant).where(
                    UserTenant.user_id == user.id,
                    UserTenant.tenant_id == invite.tenant_id,
                )
            )
        ).scalar_one_or_none()
        if existing_membership is None:
            session.add(
                UserTenant(
                    user_id=user.id,
                    tenant_id=invite.tenant_id,
                    role=invite.role,
                    invited_by=invite.invited_by,
                )
            )

        # Mark invite accepted.
        invite.accepted_at = datetime.now(tz=UTC)

        await session.commit()
        await session.refresh(user)

    exp = datetime.now(tz=UTC) + timedelta(minutes=settings.dev_jwt_ttl_minutes)
    token = issue_dev_token(user_id=str(user.id), email=user.email)

    return AuthedUserResponse(
        user=UserRead(
            id=user.id, email=user.email, full_name=user.full_name, created_at=user.created_at
        ),
        token=TokenResponse(access_token=token, expires_at=exp),
    )


@router.post("/accept-authenticated", response_model=UserRead)
async def accept_authenticated_invite(
    body: AuthenticatedInviteAcceptRequest,
    claims: TokenClaims = Depends(get_token_claims),
) -> UserRead:
    """Accept an invite using an already verified hosted-auth identity."""
    try:
        subject_id = UUID(claims.sub)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="token subject is not a UUID",
        ) from exc

    async with AsyncSessionLocal() as session:
        await session.execute(
            text("SELECT set_config('app.accepting_invite_token', :setting_value, true)"),
            {"setting_value": body.token},
        )
        invite = (
            await session.execute(select(Invite).where(Invite.token == body.token))
        ).scalar_one_or_none()

        if invite is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="invite not found")
        if invite.accepted_at is not None:
            raise HTTPException(status_code=status.HTTP_410_GONE, detail="invite already used")
        if invite.expires_at < datetime.now(tz=UTC):
            raise HTTPException(status_code=status.HTTP_410_GONE, detail="invite expired")
        if invite.email.lower() != claims.email.lower():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="invite belongs to a different email address",
            )

        await session.execute(
            text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
            {"setting_value": str(invite.tenant_id)},
        )

        user = (
            await session.execute(
                select(User).where(
                    (User.supabase_user_id == subject_id) | (User.email == claims.email)
                )
            )
        ).scalar_one_or_none()
        if user is None:
            user = User(
                id=uuid4(),
                email=claims.email,
                full_name=body.full_name or claims.user_metadata.get("full_name"),
                password_hash=None,
                supabase_user_id=subject_id,
            )
            session.add(user)
        elif user.supabase_user_id not in (None, subject_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="email is already linked to a different identity",
            )
        else:
            user.supabase_user_id = subject_id
            if body.full_name and not user.full_name:
                user.full_name = body.full_name

        membership = (
            await session.execute(
                select(UserTenant).where(
                    UserTenant.user_id == user.id,
                    UserTenant.tenant_id == invite.tenant_id,
                )
            )
        ).scalar_one_or_none()
        if membership is None:
            session.add(
                UserTenant(
                    user_id=user.id,
                    tenant_id=invite.tenant_id,
                    role=invite.role,
                    invited_by=invite.invited_by,
                )
            )

        invite.accepted_at = datetime.now(tz=UTC)
        await session.commit()
        await session.refresh(user)

    return UserRead(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        created_at=user.created_at,
    )
