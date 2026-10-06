"""Celery task: enforce the data retention windows.

Scheduled nightly by celery beat (see app/worker.py). Also runnable by hand:

    docker compose exec backend python -m app.tasks.purge_retention --dry-run
    docker compose exec backend python -m app.tasks.purge_retention
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from app.logging_config import configure_logging, get_logger
from app.services.retention import purge
from app.worker import celery_app

log = get_logger("purge_retention")


@celery_app.task(name="purge_retention")  # type: ignore[untyped-decorator]
def purge_retention() -> dict[str, int]:
    configure_logging()
    report = asyncio.run(purge())
    return {
        "conversations_deleted": report.conversations_deleted,
        "audit_rows_deleted": report.audit_rows_deleted,
        "tenants_processed": report.tenants_processed,
    }


def _cli() -> None:
    ap = argparse.ArgumentParser(description="Enforce data retention windows.")
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="report what would be deleted without deleting it",
    )
    args = ap.parse_args()
    configure_logging()
    report = asyncio.run(purge(dry_run=args.dry_run))

    verb = "would delete" if args.dry_run else "deleted"
    print(f"\ntenants processed: {report.tenants_processed}")
    print(f"{verb} conversations: {report.conversations_deleted}")
    print(f"{verb} audit rows:    {report.audit_rows_deleted}")
    if report.capped:
        print(f"\nCAPPED for {len(report.capped)} tenant(s) — more rows eligible; re-run.")
    sys.exit(0)


if __name__ == "__main__":
    _cli()
