from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class DocumentRead(BaseModel):
    id: UUID
    tenant_id: UUID
    property_id: UUID | None
    title: str
    source_url: str
    mime_type: str
    byte_size: int
    status: str  # pending | processing | ready | failed
    metadata: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class DocumentChunkRead(BaseModel):
    chunk_id: UUID
    document_id: UUID
    document_title: str
    property_id: UUID | None
    chunk_index: int
    content: str
    score: float
