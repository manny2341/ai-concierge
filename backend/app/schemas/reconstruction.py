from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class ReconstructionJobRead(BaseModel):
    id: UUID
    tenant_id: UUID
    property_id: UUID
    requested_by: UUID | None
    status: str
    provider: str
    provider_job_id: str | None
    source_image_count: int
    source_manifest: dict[str, Any]
    asset_url: str | None
    preview_poster_url: str | None
    error: str | None
    metadata: dict[str, Any]
    created_at: datetime
    updated_at: datetime
