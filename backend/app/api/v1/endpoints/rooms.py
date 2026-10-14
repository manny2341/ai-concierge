"""Room CRUD + image upload + facility linking.

Nested under /properties/{property_id}/rooms for create/list, and flat
at /rooms/{room_id} for read/update/delete/upload once the id is known.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import TenantContext, get_db_tenant_scoped, require_role, require_tenant
from app.db.models import Property, Room, RoomFacility
from app.schemas.room import RoomCreate, RoomRead, RoomUpdate
from app.services.audit import write_audit
from app.services.storage import ALLOWED_MIME, MAX_BYTES, StorageError, get_storage

property_router = APIRouter(prefix="/properties/{property_id}/rooms", tags=["rooms"])
room_router = APIRouter(prefix="/rooms", tags=["rooms"])

WRITE_ROLES = ("owner", "manager")


async def _load_facility_ids(db: AsyncSession, room_id: UUID) -> list[UUID]:
    rows = (
        await db.execute(select(RoomFacility.facility_id).where(RoomFacility.room_id == room_id))
    ).all()
    return [r[0] for r in rows]


def _to_read(room: Room, facility_ids: list[UUID]) -> RoomRead:
    storage = get_storage()
    return RoomRead(
        id=room.id,
        tenant_id=room.tenant_id,
        property_id=room.property_id,
        name=room.name,
        room_type=room.room_type,
        price_amount=room.price_amount,
        price_currency=room.price_currency,
        price_period=room.price_period,
        available_from=room.available_from,
        available_until=room.available_until,
        is_available=room.is_available,
        size_sqm=room.size_sqm,
        floor=room.floor,
        description=room.description,
        metadata=room.metadata_,
        images=[storage.read_url(url) for url in (room.images or [])],
        facility_ids=facility_ids,
        created_at=room.created_at,
        updated_at=room.updated_at,
    )


async def _get_room(db: AsyncSession, room_id: UUID) -> Room:
    room = (
        await db.execute(select(Room).where(Room.id == room_id, Room.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if room is None:
        raise HTTPException(status_code=404, detail="room not found")
    return room


async def _ensure_property(db: AsyncSession, property_id: UUID) -> None:
    exists = (
        await db.execute(
            select(Property.id).where(Property.id == property_id, Property.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if exists is None:
        raise HTTPException(status_code=404, detail="property not found")


# ─── Property-nested endpoints ───────────────────────────────────────────────


@property_router.get("", response_model=list[RoomRead])
async def list_rooms(
    property_id: UUID,
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> list[RoomRead]:
    await _ensure_property(db, property_id)
    rows = (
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
    return [_to_read(room, await _load_facility_ids(db, room.id)) for room in rows]


@property_router.post("", response_model=RoomRead, status_code=status.HTTP_201_CREATED)
async def create_room(
    property_id: UUID,
    body: RoomCreate,
    ctx: TenantContext = Depends(require_role(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> RoomRead:
    await _ensure_property(db, property_id)

    room = Room(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        property_id=property_id,
        name=body.name,
        room_type=body.room_type,
        price_amount=body.price_amount,
        price_currency=body.price_currency,
        price_period=body.price_period,
        available_from=body.available_from,
        available_until=body.available_until,
        is_available=body.is_available,
        size_sqm=body.size_sqm,
        floor=body.floor,
        description=body.description,
        images=[],
        metadata_=body.metadata,
    )
    db.add(room)
    await db.flush()

    for facility_id in body.facility_ids:
        db.add(RoomFacility(room_id=room.id, facility_id=facility_id, tenant_id=ctx.tenant_id))
    await db.flush()

    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="room.create",
        entity_type="room",
        entity_id=room.id,
        diff={"after": body.model_dump(mode="json")},
    )
    await db.commit()
    return _to_read(room, body.facility_ids)


# ─── Flat /rooms endpoints ───────────────────────────────────────────────────


@room_router.get("/{room_id}", response_model=RoomRead)
async def get_room(
    room_id: UUID,
    ctx: TenantContext = Depends(require_tenant),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> RoomRead:
    room = await _get_room(db, room_id)
    return _to_read(room, await _load_facility_ids(db, room.id))


@room_router.patch("/{room_id}", response_model=RoomRead)
async def update_room(
    room_id: UUID,
    body: RoomUpdate,
    ctx: TenantContext = Depends(require_role(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> RoomRead:
    room = await _get_room(db, room_id)

    changes = body.model_dump(exclude_unset=True, mode="json")
    facility_ids = changes.pop("facility_ids", None)

    for field, value in changes.items():
        if field == "metadata":
            room.metadata_ = value
        else:
            setattr(room, field, value)

    if facility_ids is not None:
        # Replace: drop existing, insert new set. Flush between the DELETE
        # and the INSERTs so we don't hit primary-key conflicts on rows that
        # exist in both the old and new sets.
        await db.execute(delete(RoomFacility).where(RoomFacility.room_id == room.id))
        await db.flush()
        for fid in facility_ids:
            db.add(RoomFacility(room_id=room.id, facility_id=fid, tenant_id=ctx.tenant_id))

    await db.flush()
    # Load facility_ids BEFORE commit — SET LOCAL app.current_tenant_id is
    # scoped to the current transaction, so a post-commit query has no context
    # and RLS returns zero rows.
    current_facility_ids = await _load_facility_ids(db, room.id)

    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="room.update",
        entity_type="room",
        entity_id=room.id,
        diff={
            "changed": changes,
            **({"facility_ids": facility_ids} if facility_ids is not None else {}),
        },
    )
    await db.commit()
    return _to_read(room, current_facility_ids)


@room_router.delete("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_room(
    room_id: UUID,
    ctx: TenantContext = Depends(require_role(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> None:
    room = await _get_room(db, room_id)
    room.deleted_at = datetime.now(tz=UTC)
    await db.flush()
    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="room.delete",
        entity_type="room",
        entity_id=room.id,
    )
    await db.commit()


# ─── Image upload ────────────────────────────────────────────────────────────


@room_router.post("/{room_id}/images", response_model=RoomRead, status_code=status.HTTP_201_CREATED)
async def upload_room_image(
    room_id: UUID,
    file: UploadFile = File(...),
    ctx: TenantContext = Depends(require_role(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> RoomRead:
    if not file.content_type or file.content_type not in ALLOWED_MIME:
        raise HTTPException(status_code=415, detail=f"unsupported media type: {file.content_type}")

    content = await file.read()
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="file exceeds 8 MB")

    room = await _get_room(db, room_id)

    storage = get_storage()
    try:
        url = await storage.save_image(
            tenant_id=ctx.tenant_id,
            room_id=room.id,
            filename=file.filename or "image",
            content=content,
            content_type=file.content_type,
        )
    except StorageError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Append URL to the array. SQLAlchemy needs a re-assignment to detect array change.
    room.images = [*(room.images or []), url]
    await db.flush()
    current_facility_ids = await _load_facility_ids(db, room.id)

    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="room.image.upload",
        entity_type="room",
        entity_id=room.id,
        diff={"added_url": url, "filename": file.filename, "bytes": len(content)},
    )
    await db.commit()
    return _to_read(room, current_facility_ids)


@room_router.delete("/{room_id}/images", response_model=RoomRead)
async def remove_room_image(
    room_id: UUID,
    url: str,
    ctx: TenantContext = Depends(require_role(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_tenant_scoped),
) -> RoomRead:
    room = await _get_room(db, room_id)
    storage = get_storage()
    stored_url = storage.normalize_reference(url)
    if stored_url not in (room.images or []):
        raise HTTPException(status_code=404, detail="image not on this room")
    room.images = [u for u in (room.images or []) if u != stored_url]
    await db.flush()
    current_facility_ids = await _load_facility_ids(db, room.id)

    await write_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user.id,
        action="room.image.remove",
        entity_type="room",
        entity_id=room.id,
        diff={"removed_url": stored_url},
    )
    await db.commit()
    return _to_read(room, current_facility_ids)
