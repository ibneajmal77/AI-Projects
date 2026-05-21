"""Celery application configuration."""

from celery import Celery
from celery.signals import worker_ready

from app.config import settings

celery_app = Celery(
    "docai",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,           # Ack after task completes (not before) — safe for retries
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,  # One task at a time per worker — avoid starvation
    task_soft_time_limit=90,       # Soft: raises SoftTimeLimitExceeded
    task_time_limit=120,           # Hard: kills the worker process
    task_max_retries=settings.MAX_WORKER_RETRIES,
    task_default_retry_delay=10,   # seconds

    # Priority queues
    task_queues={
        "high": {"exchange": "high", "routing_key": "high"},
        "default": {"exchange": "default", "routing_key": "default"},
        "low": {"exchange": "low", "routing_key": "low"},
    },
    task_default_queue="default",
    task_routes={
        "app.workers.tasks.process_document": {"queue": "default"},
        "app.workers.tasks.process_document_high_priority": {"queue": "high"},
        "app.workers.tasks.handle_dlq": {"queue": "low"},
    },
)


@worker_ready.connect
def on_worker_ready(**kwargs):
    import logging
    logging.getLogger(__name__).info("Celery worker ready — queues: high, default, low")
