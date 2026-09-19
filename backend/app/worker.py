"""Celery entrypoint. Task modules are registered in Phase 6 (RAG ingestion)."""

from celery import Celery

from app.config import get_settings

_settings = get_settings()

celery_app = Celery(
    "ai_concierge",
    broker=str(_settings.redis_url),
    backend=str(_settings.redis_url),
    include=[
        "app.tasks.embed_document",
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
)
