"""Data retention purge.

database-design.md section 7: conversations and messages are hard-deleted after
90 days (configurable per tenant), audit_log after two years. Neither was
implemented, so guest transcripts — which contain the PII the crypto module
exists to protect — accumulated indefinitely. Under GDPR that is a
storage-limitation failure, not merely untidy.

Design notes:

* Deletion is **hard**, not a soft flag. A soft delete would leave the PII in
  place, which defeats the point.
* ``messages`` cascades from ``conversations``, and ``recommendations`` cascades
  too, so deleting the conversation row is sufficient.
* Guests are deliberately *not* purged here. A guest row can be referenced by a
  viewing request, which is a business record a tenant may need after the
  transcript is gone. Guest erasure is the DSR endpoint's job
  (``runbooks/gdpr-dsr.md``), where it is an explicit, audited act.
* Each run is capped. A tenant that sets a one-day window by mistake should
  produce a loud warning, not a silent mass deletion.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.session import AsyncSessionLocal
from app.logging_config import get_logger

_log = get_logger("retention")


@dataclass
class PurgeReport:
    conversations_deleted: int = 0
    audit_rows_deleted: int = 0
    tenants_processed: int = 0
    capped: list[str] = field(default_factory=list)
    dry_run: bool = False


async def _tenant_windows(session: AsyncSession) -> list[tuple[str, int]]:
    """Each tenant's effective retention window in days."""
    default = get_settings().retention_days_default
    rows = (
        (
            await session.execute(
                text("SELECT id, conversation_retention_days FROM tenants ORDER BY created_at")
            )
        )
        .mappings()
        .all()
    )
    out: list[tuple[str, int]] = []
    for r in rows:
        days = r["conversation_retention_days"]
        out.append((str(r["id"]), int(days) if days is not None else default))
    return out


async def purge(dry_run: bool = False) -> PurgeReport:
    """Delete conversations past their tenant's window, and stale audit rows."""
    settings = get_settings()
    report = PurgeReport(dry_run=dry_run)
    cap = settings.retention_max_deletes_per_run

    async with AsyncSessionLocal() as session:
        for tenant_id, days in await _tenant_windows(session):
            report.tenants_processed += 1
            if days <= 0:
                # Explicitly disabled for this tenant.
                continue

            await session.execute(
                text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
                {"setting_value": tenant_id},
            )

            doomed = (
                (
                    await session.execute(
                        text(
                            "SELECT id FROM conversations "
                            "WHERE started_at < now() - make_interval(days => :days) "
                            "ORDER BY started_at LIMIT :cap"
                        ),
                        {"days": days, "cap": cap + 1},
                    )
                )
                .scalars()
                .all()
            )

            if len(doomed) > cap:
                # More than one run's worth. Trim to the cap and flag it rather
                # than deleting an unbounded amount in one transaction.
                doomed = list(doomed)[:cap]
                report.capped.append(tenant_id)
                _log.warning(
                    "retention.capped",
                    tenant_id=tenant_id,
                    cap=cap,
                    detail="more rows are eligible than one run deletes; re-run",
                )

            if not doomed:
                continue

            if not dry_run:
                # messages and recommendations cascade from conversations.
                await session.execute(
                    text("DELETE FROM conversations WHERE id = ANY(CAST(:ids AS uuid[]))"),
                    {"ids": "{" + ",".join(str(d) for d in doomed) + "}"},
                )
            report.conversations_deleted += len(doomed)
            _log.info(
                "retention.conversations",
                tenant_id=tenant_id,
                window_days=days,
                deleted=len(doomed),
                dry_run=dry_run,
            )

        # audit_log is not tenant-scoped by RLS in the same way and has its own,
        # much longer window.
        if settings.audit_retention_days > 0:
            if dry_run:
                n = (
                    await session.execute(
                        text(
                            "SELECT count(*) FROM audit_log "
                            "WHERE created_at < now() - make_interval(days => :days)"
                        ),
                        {"days": settings.audit_retention_days},
                    )
                ).scalar_one()
                report.audit_rows_deleted = int(n or 0)
            else:
                # RETURNING rather than rowcount: Result is not typed as having
                # rowcount, and counting returned ids is exact either way.
                deleted = (
                    (
                        await session.execute(
                            text(
                                "DELETE FROM audit_log "
                                "WHERE created_at < now() - make_interval(days => :days) "
                                "RETURNING id"
                            ),
                            {"days": settings.audit_retention_days},
                        )
                    )
                    .scalars()
                    .all()
                )
                report.audit_rows_deleted = len(deleted)

        if not dry_run:
            await session.commit()

    _log.info(
        "retention.done",
        conversations_deleted=report.conversations_deleted,
        audit_rows_deleted=report.audit_rows_deleted,
        tenants=report.tenants_processed,
        dry_run=dry_run,
    )
    return report
