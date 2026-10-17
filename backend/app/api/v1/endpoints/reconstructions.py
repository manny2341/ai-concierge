"""Private 3D reconstruction job orchestration."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, require_role, require_tenant
from app.db.models import Property, ReconstructionJob, Room
from app.schemas.reconstruction import ReconstructionJobRead
from app.services.audit import write_audit

property_router = APIRouter(
    prefix="/properties/{property_id}/reconstructions", tags=["reconstructions"]
)
job_router = APIRouter(prefix="/reconstructions", tags=["reconstructions"])

WRITE_ROLES = ("owner", "manager")
ACTIVE_STATUSES = ("queued", "validating", "awaiting_provider", "submitted", "processing")
MINIMUM_TOTAL_PHOTOS = 20
MINIMUM_PHOTOS_PER_ROOM = 8


def _to_read(job: ReconstructionJob) -> ReconstructionJobRead:
    return ReconstructionJobRead(
        id=job.id,
        tenant_id=job.tenant_id,
        property_id=job.property_id,
        requested_by=job.requested_by,
        status=job.status,
        provider=job.provider,
        provider_job_id=job.provider_job_id,
        source_image_count=job.source_image_count,
        source_manifest=job.source_manifest,
        asset_url=job.asset_url,
        preview_poster_url=job.preview_poster_url,
        error=job.error,
        metadata=job.metadata_,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


async def _ensure_property(db: AsyncSession, property_id: UUID) -> Property:
    prop = (
        await db.execute(
            select(Property).where(Property.id == property_id, Property.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if prop is None:
        raise HTTPException(status_code=404, detail="property not found")
    return prop


@property_router.get("", response_model=list[ReconstructionJobRead])
async def list_reconstruction_jobs(
    property_id: UUID,
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> list[ReconstructionJobRead]:
    await _ensure_property(db, property_id)
    jobs = (
        (
            await db.execute(
                select(ReconstructionJob)
                .where(ReconstructionJob.property_id == property_id)
                .order_by(ReconstructionJob.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [_to_read(job) for job in jobs]


@property_router.post("", response_model=ReconstructionJobRead, status_code=status.HTTP_201_CREATED)
async def create_reconstruction_job(
    property_id: UUID,
    ctx: TenantContext = Depends(require_role(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> ReconstructionJobRead:
    await _ensure_property(db, property_id)

    active = (
        await db.execute(
            select(ReconstructionJob.id)
            .where(
                ReconstructionJob.property_id == property_id,
                ReconstructionJob.status.in_(ACTIVE_STATUSES),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if active is not None:
        raise HTTPException(status_code=409, detail="a reconstruction job is already active")

    rooms = (
        (
            await db.execute(
                select(Room)
                .where(Room.property_id == property_id, Room.deleted_at.is_(None))
                .order_by(Room.created_at)
            )
        )
        .scalars()
        .all()
    )
    if not rooms:
        raise HTTPException(status_code=422, detail="add at least one room before reconstruction")

    total_images = sum(len(room.images or []) for room in rooms)
    undercovered = [
        f"{room.name} ({len(room.images or [])}/{MINIMUM_PHOTOS_PER_ROOM})"
        for room in rooms
        if len(room.images or []) < MINIMUM_PHOTOS_PER_ROOM
    ]
    if total_images < MINIMUM_TOTAL_PHOTOS or undercovered:
        problems: list[str] = []
        if total_images < MINIMUM_TOTAL_PHOTOS:
            problems.append(f"add {MINIMUM_TOTAL_PHOTOS - total_images} more property photos")
        if undercovered:
            problems.append("room coverage is low: " + ", ".join(undercovered))
        raise HTTPException(status_code=422, detail="Capture is not ready: " + "; ".join(problems))

    job = ReconstructionJob(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        property_id=property_id,
        requested_by=ctx.user.id,
        status="queued",
        provider="manual",
        source_image_count=total_images,
        source_manifest={},
        metadata_={"capture_version": 1},
    )
    db.add(job)
    await db.flush()
    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="reconstruction.create",
        entity_type="reconstruction_job",
        entity_id=job.id,
        diff={"property_id": str(property_id), "source_image_count": total_images},
    )
    await db.commit()

    from app.tasks.process_reconstruction import process_reconstruction

    process_reconstruction.delay(str(job.id), str(ctx.tenant_id))
    return _to_read(job)


@job_router.get("/{job_id}", response_model=ReconstructionJobRead)
async def get_reconstruction_job(
    job_id: UUID,
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> ReconstructionJobRead:
    job = (
        await db.execute(select(ReconstructionJob).where(ReconstructionJob.id == job_id))
    ).scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=404, detail="reconstruction job not found")
    return _to_read(job)
