"""
Prometheus metrics setup and custom application counters.

Node.js equivalent: prom-client + express-prom-bundle middleware.
"""

from fastapi import FastAPI
from prometheus_client import Gauge, Info
from prometheus_fastapi_instrumentator import Instrumentator

from app.core.config import Settings

APP_INFO = Info(
    "collabforge_app",
    "CollabForge application build metadata",
)
WEBSOCKET_CONNECTIONS = Gauge(
    "collabforge_websocket_connections_active",
    "Number of active WebSocket connections on this instance",
)


def init_app_info(*, version: str, environment: str) -> None:
    """Publish static build labels scraped by Prometheus."""
    APP_INFO.info({"version": version, "environment": environment})


def record_websocket_connections(count: int) -> None:
    """Update the live WebSocket connection gauge."""
    WEBSOCKET_CONNECTIONS.set(count)


def setup_metrics(app: FastAPI, settings: Settings) -> None:
    """
    Instrument HTTP traffic and expose the Prometheus scrape endpoint.

    Skipped entirely when METRICS_ENABLED=false (e.g. locked-down production).
    """
    if not settings.metrics_enabled:
        return

    excluded = [
        settings.metrics_path,
        f"{settings.api_v1_prefix}/health",
        f"{settings.api_v1_prefix}/ready",
        "/docs",
        "/redoc",
        "/openapi.json",
    ]

    instrumentator = (
        Instrumentator(
            should_group_status_codes=True,
            should_ignore_untemplated=True,
            excluded_handlers=excluded,
        )
        .instrument(app)
    )
    instrumentator.expose(
        app,
        endpoint=settings.metrics_path,
        include_in_schema=False,
    )
