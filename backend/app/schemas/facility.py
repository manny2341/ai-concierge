from uuid import UUID

from pydantic import BaseModel


class FacilityRead(BaseModel):
    id: UUID
    tenant_id: UUID | None  # NULL = global catalog
    key: str
    label: str
    category: str | None
    icon: str | None
