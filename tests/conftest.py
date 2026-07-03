"""
Pytest fixtures shared across tests.

Node.js equivalent: jest.setup.ts or test helpers.
"""

import fakeredis
import fakeredis.aioredis
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.testclient import TestClient

from app.core.config import AppEnvironment, Settings
from app.infrastructure.cache import CacheManager, CacheService
from app.infrastructure.database.base import Base
from app.infrastructure.database.manager import DatabaseManager
from app.infrastructure.tasks import CeleryTaskDispatcher
from app.main import create_app
from app.workers.celery_app import celery_app


@pytest.fixture
def test_settings() -> Settings:
    """Isolated settings for tests — uses in-memory SQLite (no Docker required)."""
    return Settings(
        app_name="CollabForge-Test",
        app_env=AppEnvironment.TESTING,
        app_debug=True,
        secret_key="test-secret-key-with-32-chars-min",
        cors_origins=["http://localhost:3000"],
        log_level="DEBUG",
        log_json=True,
        database_url="sqlite+aiosqlite://",
        database_pool_size=1,
        database_max_overflow=0,
        database_echo=False,
        redis_url="redis://localhost:6379/0",
        redis_key_prefix="collabforge-test",
        rate_limit_enabled=False,
        celery_task_always_eager=True,
    )


@pytest.fixture(autouse=True)
def _celery_eager_mode(test_settings: Settings) -> None:
    """Run Celery tasks synchronously in tests — no worker process required."""
    celery_app.conf.task_always_eager = test_settings.celery_task_always_eager
    celery_app.conf.task_eager_propagates = test_settings.celery_task_always_eager


@pytest.fixture
async def db_manager(test_settings: Settings) -> DatabaseManager:
    """Database manager with schema created in memory."""
    manager = DatabaseManager(test_settings)
    async with manager.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    await manager.connect()
    yield manager
    await manager.disconnect()


@pytest.fixture
async def cache_manager(test_settings: Settings) -> CacheManager:
    """Redis manager backed by fakeredis (no Docker required)."""
    server = fakeredis.FakeServer()
    redis = fakeredis.aioredis.FakeRedis(server=server, decode_responses=True)
    manager = CacheManager(test_settings, redis_client=redis)
    manager._fake_server = server  # noqa: SLF001 — test-only shared pub/sub bus
    await manager.connect()
    yield manager
    await manager.disconnect()


@pytest.fixture
def cache_service(cache_manager: CacheManager, test_settings: Settings) -> CacheService:
    """Cache-aside service for application-layer tests."""
    return CacheService(cache_manager, test_settings)


@pytest.fixture
async def db_session(db_manager: DatabaseManager) -> AsyncSession:
    """Single database session for repository/integration tests."""
    async with db_manager.session_factory() as session:
        yield session


@pytest.fixture
async def client(
    test_settings: Settings,
    db_manager: DatabaseManager,
    cache_manager: CacheManager,
    cache_service: CacheService,
) -> AsyncClient:
    """
    Async HTTP test client with lifespan (DB + Redis connected).

    Python: pytest-asyncio runs async fixtures.
    Node.js equivalent: supertest(app) but natively async.
    """
    app = create_app(settings=test_settings)
    app.state.db_manager = db_manager
    app.state.cache_manager = cache_manager
    app.state.cache_service = cache_service
    app.state.task_dispatcher = CeleryTaskDispatcher()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def ws_client(test_settings: Settings) -> TestClient:
    """
    Sync test client for WebSocket endpoints.

    FakeRedis is created inside TestClient's event loop via lifespan
    (test_fakeredis_server) to avoid cross-loop RuntimeError.
    """
    app = create_app(settings=test_settings)
    app.state.test_fakeredis_server = fakeredis.FakeServer()
    app.state.task_dispatcher = CeleryTaskDispatcher()

    with TestClient(app) as tc:
        yield tc
