"""Property CRUD."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, require_role, require_tenant
from app.db.models import Property, Room
from app.schemas.property import PropertyCreate, PropertyRead, PropertyUpdate
from app.services.audit import write_audit
from app.services.storage import ALLOWED_MIME, MAX_BYTES, StorageError, get_storage

router = APIRouter(prefix="/properties", tags=["properties"])

WRITE_ROLES = ("owner", "manager")


def _to_read(prop: Property, room_count: int) -> PropertyRead:
    storage = get_storage()
    return PropertyRead(
        id=prop.id,
        tenant_id=prop.tenant_id,
        name=prop.name,
        type=prop.type,
        address_line1=prop.address_line1,
        address_line2=prop.address_line2,
        city=prop.city,
        postcode=prop.postcode,
        country=prop.country,
        latitude=prop.latitude,
        longitude=prop.longitude,
        description=prop.description,
        hero_image_url=storage.read_url(prop.hero_image_url) if prop.hero_image_url else None,
        metadata=prop.metadata_,
        room_count=room_count,
        created_at=prop.created_at,
        updated_at=prop.updated_at,
    )


@router.get("", response_model=list[PropertyRead])
async def list_properties(
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> list[PropertyRead]:
    stmt = (
        select(
            Property,
            func.count(Room.id).filter(Room.deleted_at.is_(None)).label("room_count"),
        )
        .outerjoin(Room, Room.property_id == Property.id)
        .where(Property.deleted_at.is_(None))
        .group_by(Property.id)
        .order_by(Property.created_at.desc())
    )
    rows = (await db.execute(stmt)).all()
    return [_to_read(prop, int(rc or 0)) for prop, rc in rows]


@router.post("", response_model=PropertyRead, status_code=status.HTTP_201_CREATED)
async def create_property(
    body: PropertyCreate,
    ctx: TenantContext = Depends(require_role(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> PropertyRead:
    prop = Property(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        name=body.name,
        type=body.type,
        address_line1=body.address_line1,
        address_line2=body.address_line2,
        city=body.city,
        postcode=body.postcode,
        country=body.country,
        latitude=body.latitude,
        longitude=body.longitude,
        description=body.description,
        hero_image_url=body.hero_image_url,
        metadata_=body.metadata,
    )
    db.add(prop)
    await db.flush()
    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="property.create",
        entity_type="property",
        entity_id=prop.id,
        diff={"after": body.model_dump(mode="json")},
    )
    await db.commit()
    return _to_read(prop, 0)


@router.get("/{property_id}", response_model=PropertyRead)
async def get_property(
    property_id: UUID,
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> PropertyRead:
    prop = (
        await db.execute(
            select(Property).where(
                Property.id == property_id,
                Property.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if prop is None:
        raise HTTPException(status_code=404, detail="property not found")
    rc = (
        await db.execute(
            select(func.count(Room.id)).where(
                Room.property_id == property_id, Room.deleted_at.is_(None)
            )
        )
    ).scalar_one()
    return _to_read(prop, int(rc or 0))


@router.post(
    "/{property_id}/hero-image",
    response_model=PropertyRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_property_hero_image(
    property_id: UUID,
    file: UploadFile = File(...),
    ctx: TenantContext = Depends(require_role(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> PropertyRead:
    """Upload the real property photo guests see alongside room-specific images."""
    if not file.content_type or file.content_type not in ALLOWED_MIME:
        raise HTTPException(status_code=415, detail=f"unsupported media type: {file.content_type}")

    content = await file.read()
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="file exceeds 8 MB")

    prop = (
        await db.execute(
            select(Property).where(Property.id == property_id, Property.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if prop is None:
        raise HTTPException(status_code=404, detail="property not found")

    storage = get_storage()
    try:
        stored_url = await storage.save_image(
            tenant_id=ctx.tenant_id,
            room_id=prop.id,
            filename=file.filename or "property-image",
            content=content,
            content_type=file.content_type,
        )
    except StorageError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    previous_url = prop.hero_image_url
    prop.hero_image_url = stored_url
    await db.flush()
    room_count = (
        await db.execute(
            select(func.count(Room.id)).where(
                Room.property_id == property_id,
                Room.deleted_at.is_(None),
            )
        )
    ).scalar_one()
    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="property.hero_image.upload",
        entity_type="property",
        entity_id=prop.id,
        diff={
            "previous_url": previous_url,
            "added_url": stored_url,
            "filename": file.filename,
            "bytes": len(content),
        },
    )
    await db.commit()
    return _to_read(prop, int(room_count or 0))


@router.patch("/{property_id}", response_model=PropertyRead)
async def update_property(
    property_id: UUID,
    body: PropertyUpdate,
    ctx: TenantContext = Depends(require_role(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> PropertyRead:
    prop = (
        await db.execute(
            select(Property).where(Property.id == property_id, Property.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if prop is None:
        raise HTTPException(status_code=404, detail="property not found")

    changes = body.model_dump(exclude_unset=True, mode="json")
    for field, value in changes.items():
        if field == "metadata":
            prop.metadata_ = value
        else:
            setattr(prop, field, value)

    await db.flush()
    # Fetch room count BEFORE commit — RLS context is scoped to this transaction.
    rc = (
        await db.execute(
            select(func.count(Room.id)).where(
                Room.property_id == property_id, Room.deleted_at.is_(None)
            )
        )
    ).scalar_one()

    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="property.update",
        entity_type="property",
        entity_id=prop.id,
        diff={"changed": changes},
    )
    await db.commit()
    return _to_read(prop, int(rc or 0))


@router.delete("/{property_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_property(
    property_id: UUID,
    ctx: TenantContext = Depends(require_role(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> None:
    prop = (
        await db.execute(
            select(Property).where(Property.id == property_id, Property.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if prop is None:
        raise HTTPException(status_code=404, detail="property not found")
    prop.deleted_at = datetime.now(tz=UTC)

    await db.flush()
    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="property.delete",
        entity_type="property",
        entity_id=prop.id,
    )
    await db.commit()
