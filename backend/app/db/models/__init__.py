"""SQLAlchemy models. Imported here so Alembic autogenerate sees the metadata."""

from app.db.models.audit import AuditLog
from app.db.models.conversation import (
    Conversation,
    Guest,
    Message,
    Recommendation,
    ViewingRequest,
)
from app.db.models.document import Document, DocumentChunk
from app.db.models.property import Facility, Property, ReconstructionJob, Room, RoomFacility
from app.db.models.tenant import Invite, Tenant, TenantScoringConfig, User, UserTenant

__all__ = [
    "AuditLog",
    "Conversation",
    "Document",
    "DocumentChunk",
    "Facility",
    "Guest",
    "Invite",
    "Message",
    "Property",
    "Recommendation",
    "ReconstructionJob",
    "Room",
    "RoomFacility",
    "Tenant",
    "TenantScoringConfig",
    "User",
    "UserTenant",
    "ViewingRequest",
]
