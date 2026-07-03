"""Prometheus metrics endpoint tests."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.infrastructure.cache import CacheManager, CacheService
from app.infrastructure.database.manager import DatabaseManager
from app.infrastructure.tasks import CeleryTaskDispatcher
from app.main import create_app


@pytest.mark.asyncio
async def test_metrics_endpoint_returns_prometheus_format(client: AsyncClient) -> None:
    await client.get("/api/v1/health")

    response = await client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    body = response.text
    assert "http_requests_total" in body
    assert "collabforge_app_info" in body
    assert "collabforge_websocket_connections_active" in body


@pytest.mark.asyncio
async def test_metrics_endpoint_not_rate_limited(client: AsyncClient) -> None:
    for _ in range(5):
        response = await client.get("/metrics")
        assert response.status_code == 200
        assert "X-RateLimit-Remaining" not in response.headers


@pytest.mark.asyncio
async def test_metrics_disabled_when_setting_off(
    test_settings: Settings,
    db_manager: DatabaseManager,
    cache_manager: CacheManager,
    cache_service: CacheService,
) -> None:
    settings = test_settings.model_copy(update={"metrics_enabled": False})
    app = create_app(settings=settings)
    app.state.db_manager = db_manager
    app.state.cache_manager = cache_manager
    app.state.cache_service = cache_service
    app.state.task_dispatcher = CeleryTaskDispatcher()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/metrics")

    assert response.status_code == 404
