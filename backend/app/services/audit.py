"""Write to audit_log. Every tenant-scoped mutation should call this."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def write_audit(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    actor_user_id: UUID | None,
    action: str,
    entity_type: str,
    entity_id: UUID | None = None,
    diff: dict[str, Any] | None = None,
) -> None:
    """Insert a row into audit_log. Caller must be in the correct tenant context."""
    import json

    await session.execute(
        text(
            "INSERT INTO audit_log (id, tenant_id, actor_user_id, action, entity_type, "
            "entity_id, diff) "
            "VALUES (:id, :tid, :actor, :action, :etype, :eid, CAST(:diff AS jsonb))"
        ),
        {
            "id": uuid4(),
            "tid": tenant_id,
            "actor": actor_user_id,
            "action": action,
            "etype": entity_type,
            "eid": entity_id,
            "diff": json.dumps(diff) if diff is not None else None,
        },
    )
