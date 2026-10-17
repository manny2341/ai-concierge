"""Prepare a tenant-isolated property capture package for 3D reconstruction.

The capture validation and manifest generation run on the existing Celery worker.
GPU execution is deliberately provider-neutral: until a provider adapter is
configured, the job stops at ``awaiting_provider`` rather than pretending that
a model was produced.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.logging_config import configure_logging, get_logger
from app.worker import celery_app

MINIMUM_TOTAL_PHOTOS = 20
MINIMUM_PHOTOS_PER_ROOM = 8


async def _set_tenant(session: AsyncSession, tenant_id: str) -> None:
    await session.execute(
        text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
        {"setting_value": tenant_id},
    )


async def _set_job_status(
    session: AsyncSession,
    job_id: UUID,
    status: str,
    *,
    manifest: dict[str, Any] | None = None,
    image_count: int | None = None,
    error: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    await session.execute(
        text(
            "UPDATE reconstruction_jobs SET status = :status, "
            "source_manifest = COALESCE(CAST(:manifest AS jsonb), source_manifest), "
            "source_image_count = COALESCE(:image_count, source_image_count), "
            "error = :error, metadata = metadata || CAST(:metadata AS jsonb), "
            "updated_at = now() WHERE id = :job_id"
        ),
        {
            "status": status,
            "manifest": json.dumps(manifest) if manifest is not None else None,
            "image_count": image_count,
            "error": error,
            "metadata": json.dumps(metadata or {}),
            "job_id": str(job_id),
        },
    )


async def _process_reconstruction_async(job_id_str: str, tenant_id: str) -> None:
    log = get_logger("process_reconstruction")
    job_id = UUID(job_id_str)

    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        job = (
            (
                await session.execute(
                    text(
                        "SELECT id, property_id, status FROM reconstruction_jobs "
                        "WHERE id = :job_id"
                    ),
                    {"job_id": job_id_str},
                )
            )
            .mappings()
            .one_or_none()
        )
        if job is None:
            log.error("reconstruction.job_not_found", job_id=job_id_str)
            return
        await _set_job_status(session, job_id, "validating")
        await session.commit()

    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        rows = (
            (
                await session.execute(
                    text(
                        "SELECT id, name, room_type, images FROM rooms "
                        "WHERE property_id = :property_id AND deleted_at IS NULL "
                        "ORDER BY created_at"
                    ),
                    {"property_id": str(job["property_id"])},
                )
            )
            .mappings()
            .all()
        )
        rooms = [
            {
                "room_id": str(row["id"]),
                "name": row["name"],
                "room_type": row["room_type"],
                "images": list(row["images"] or []),
            }
            for row in rows
        ]
        total_images = sum(len(room["images"]) for room in rooms)
        undercovered = [
            room["name"] for room in rooms if len(room["images"]) < MINIMUM_PHOTOS_PER_ROOM
        ]
        if total_images < MINIMUM_TOTAL_PHOTOS or undercovered:
            error = "Capture changed after submission and no longer meets coverage requirements."
            await _set_job_status(
                session,
                job_id,
                "failed",
                image_count=total_images,
                error=error,
                metadata={"undercovered_rooms": undercovered},
            )
            await session.commit()
            log.warning(
                "reconstruction.capture_invalid",
                job_id=job_id_str,
                image_count=total_images,
                undercovered_rooms=undercovered,
            )
            return

        manifest = {
            "version": 1,
            "property_id": str(job["property_id"]),
            "rooms": rooms,
            "recommended_output": "gaussian_splat",
            "privacy": "private",
        }
        await _set_job_status(
            session,
            job_id,
            "awaiting_provider",
            manifest=manifest,
            image_count=total_images,
            metadata={
                "next_action": "Connect a GPU reconstruction provider adapter",
                "manifest_ready": True,
            },
        )
        await session.commit()
        log.info(
            "reconstruction.manifest_ready",
            job_id=job_id_str,
            rooms=len(rooms),
            image_count=total_images,
        )


@celery_app.task(name="process_reconstruction")  # type: ignore[untyped-decorator]
def process_reconstruction(job_id: str, tenant_id: str) -> None:
    configure_logging()
    asyncio.run(_process_reconstruction_async(job_id, tenant_id))
