"""
Celery application factory.

Node.js equivalent: BullMQ / Bee-Queue worker process with Redis broker.
"""

from celery import Celery
from celery.schedules import crontab

from app.core.config import Settings, get_settings

settings = get_settings()

celery_app = Celery(
    "collabforge",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "app.workers.tasks.notifications",
        "app.workers.tasks.maintenance",
    ],
)

celery_app.conf.update(
    task_default_queue=settings.celery_default_queue,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_always_eager=settings.celery_task_always_eager,
    task_eager_propagates=settings.celery_task_always_eager,
    beat_schedule={
        "cleanup-stale-cache-keys": {
            "task": "app.workers.tasks.maintenance.cleanup_stale_cache",
            "schedule": crontab(hour=3, minute=0),
        },
        "worker-health-ping": {
            "task": "app.workers.tasks.maintenance.worker_health_ping",
            "schedule": crontab(minute=0),
        },
    },
)


def create_celery_app(custom_settings: Settings | None = None) -> Celery:
    """Create a Celery app with optional settings override (tests)."""
    if custom_settings is None:
        return celery_app

    app = Celery(
        "collabforge",
        broker=custom_settings.celery_broker_url,
        backend=custom_settings.celery_result_backend,
        include=[
            "app.workers.tasks.notifications",
            "app.workers.tasks.maintenance",
        ],
    )
    app.conf.update(
        task_default_queue=custom_settings.celery_default_queue,
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_always_eager=custom_settings.celery_task_always_eager,
        task_eager_propagates=custom_settings.celery_task_always_eager,
    )
    return app
