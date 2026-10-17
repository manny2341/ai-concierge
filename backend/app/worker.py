"""Celery entrypoint. Task modules are registered in Phase 6 (RAG ingestion)."""

from celery import Celery
from celery.schedules import crontab

from app import __version__
from app.config import get_settings

_settings = get_settings()

if _settings.sentry_dsn:
    import sentry_sdk
    from sentry_sdk.integrations.celery import CeleryIntegration

    sentry_sdk.init(
        dsn=_settings.sentry_dsn,
        environment=_settings.environment,
        release=f"ai-concierge@{__version__}",
        traces_sample_rate=0.1 if _settings.environment == "production" else 1.0,
        profiles_sample_rate=0.1 if _settings.environment == "production" else 0.0,
        send_default_pii=False,
        integrations=[CeleryIntegration(propagate_traces=True)],
    )

celery_app = Celery(
    "ai_concierge",
    broker=str(_settings.redis_url),
    backend=str(_settings.redis_url),
    include=[
        "app.tasks.embed_document",
        "app.tasks.process_reconstruction",
        "app.tasks.purge_retention",
        # "app.tasks.summarise_conversation",  # Phase 7
    ],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=600,
    worker_prefetch_multiplier=1,
    # Nightly retention purge. database-design.md section 7 requires hard
    # deletion of conversations past their window; without a schedule the
    # implementation would never run. 02:30 UTC is outside the traffic a
    # property-enquiry product sees.
    beat_schedule={
        "purge-retention-nightly": {
            "task": "purge_retention",
            "schedule": crontab(hour=2, minute=30),
        },
    },
)
