"""Tests for HTTP middleware (correlation ID, security headers, rate limiting)."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.constants import REQUEST_ID_HEADER
from app.infrastructure.cache import CacheManager, CacheService
from app.infrastructure.database.manager import DatabaseManager
from app.main import create_app

CUSTOM_REQUEST_ID = "test-correlation-id-12345"


@pytest.mark.asyncio
async def test_response_includes_request_id_header(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    assert REQUEST_ID_HEADER in response.headers
    assert len(response.headers[REQUEST_ID_HEADER]) > 0


@pytest.mark.asyncio
async def test_client_provided_request_id_is_echoed(client: AsyncClient) -> None:
    response = await client.get(
        "/api/v1/health",
        headers={REQUEST_ID_HEADER: CUSTOM_REQUEST_ID},
    )
    assert response.status_code == 200
    assert response.headers[REQUEST_ID_HEADER] == CUSTOM_REQUEST_ID


@pytest.mark.asyncio
async def test_security_headers_present(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert response.headers["X-XSS-Protection"] == "0"
    assert "geolocation=()" in response.headers["Permissions-Policy"]


@pytest.fixture
async def rate_limited_client(
    test_settings: Settings,
    db_manager: DatabaseManager,
    cache_manager: CacheManager,
    cache_service: CacheService,
) -> AsyncClient:
    """Client with a very low rate limit for 429 tests."""
    settings = test_settings.model_copy(
        update={
            "rate_limit_enabled": True,
            "rate_limit_requests": 2,
            "rate_limit_window_seconds": 60,
        }
    )
    app = create_app(settings=settings)
    app.state.db_manager = db_manager
    app.state.cache_manager = cache_manager
    app.state.cache_service = cache_service

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_rate_limit_returns_429_when_exceeded(
    rate_limited_client: AsyncClient,
) -> None:
    for _ in range(2):
        response = await rate_limited_client.get("/api/v1/auth/me")
        assert response.status_code == 401

    response = await rate_limited_client.get("/api/v1/auth/me")
    assert response.status_code == 429
    assert response.json()["detail"] == "Too many requests. Please try again later."
    assert "Retry-After" in response.headers
    assert response.headers["X-RateLimit-Remaining"] == "0"


@pytest.mark.asyncio
async def test_health_endpoint_exempt_from_rate_limit(
    rate_limited_client: AsyncClient,
) -> None:
    for _ in range(5):
        response = await rate_limited_client.get("/api/v1/health")
        assert response.status_code == 200
