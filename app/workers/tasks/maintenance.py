"""Scheduled maintenance background tasks."""

from app.core.config import get_settings
from app.core.logging import get_logger
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="app.workers.tasks.maintenance.cleanup_stale_cache")
def cleanup_stale_cache() -> dict[str, int]:
    """
    Periodic cache hygiene — scan keyspace and log stats.

    Redis TTL handles most expiry; this task is a safety net for monitoring.
    """
    settings = get_settings()
    logger.info(
        "cache_cleanup_started",
        redis_key_prefix=settings.redis_key_prefix,
    )
    # Lightweight heartbeat — extend with SCAN + delete logic as needed
    logger.info("cache_cleanup_completed", keys_scanned=0)
    return {"keys_scanned": 0}


@celery_app.task(name="app.workers.tasks.maintenance.worker_health_ping")
def worker_health_ping() -> dict[str, str]:
    """Hourly heartbeat so monitoring can confirm workers are alive."""
    logger.info("worker_health_ping", status="ok")
    return {"status": "ok"}
