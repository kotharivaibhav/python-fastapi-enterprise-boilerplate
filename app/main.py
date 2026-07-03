"""
FastAPI application factory and lifespan management.

Node.js equivalent:
  - `app.ts` (Express/Fastify bootstrap)
  - `process.on('SIGTERM')` shutdown hooks → lifespan context manager
"""

import utils.http_session
import utils.transport
import utils.session
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.api.exception_handlers import register_exception_handlers
from app.api.middleware.setup import register_middleware
from app.api.v1.router import api_v1_router
from app.application.services.auth_service import AuthService
from app.application.services.board_service import BoardService
from app.application.services.channel_service import ChannelService
from app.application.services.document_service import DocumentService
from app.application.services.realtime_service import RealtimeService
from app.core.config import AppEnvironment, Settings, get_settings
from app.core.logging import get_logger, setup_logging
from app.core.metrics import init_app_info, setup_metrics
from app.infrastructure.cache import CacheManager, CacheService
from app.infrastructure.database import DatabaseManager
from app.infrastructure.realtime import RealtimeManager
from app.infrastructure.tasks import CeleryTaskDispatcher
from app.websocket.router import router as ws_router

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    Application lifespan — startup and shutdown hooks.

    Python concept: async context manager (@asynccontextmanager).
    Node.js equivalent:
        app.on('ready', ...)  and  process.on('SIGTERM', ...)

    Why async context manager?
    - Guaranteed cleanup even on crash (like try/finally)
    - Native FastAPI integration via lifespan parameter
    """
    settings: Settings = app.state.settings

    # ── STARTUP ──
    setup_logging(settings)
    logger.info(
        "application_starting",
        app_name=settings.app_name,
        version=__version__,
        environment=settings.app_env.value,
        metrics_enabled=settings.metrics_enabled,
    )
    if settings.metrics_enabled:
        init_app_info(version=__version__, environment=settings.app_env.value)

    db_manager = getattr(app.state, "db_manager", None)
    owns_db_manager = db_manager is None

    if owns_db_manager:
        db_manager = DatabaseManager(settings)
        await db_manager.connect()
        app.state.db_manager = db_manager
        if settings.app_env == AppEnvironment.TESTING:
            from app.infrastructure.database.base import Base

            async with db_manager.engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)

    cache_manager = getattr(app.state, "cache_manager", None)
    owns_cache_manager = cache_manager is None
    test_fakeredis_server = getattr(app.state, "test_fakeredis_server", None)

    if owns_cache_manager:
        if test_fakeredis_server is not None:
            import fakeredis.aioredis

            redis = fakeredis.aioredis.FakeRedis(
                server=test_fakeredis_server,
                decode_responses=True,
            )
            cache_manager = CacheManager(settings, redis_client=redis)
            app.state.pubsub_redis = fakeredis.aioredis.FakeRedis(
                server=test_fakeredis_server,
                decode_responses=True,
            )
        else:
            cache_manager = CacheManager(settings)
        await cache_manager.connect()
        app.state.cache_manager = cache_manager

    if not getattr(app.state, "task_dispatcher", None):
        app.state.task_dispatcher = CeleryTaskDispatcher()
    app.state.cache_service = CacheService(cache_manager, settings)

    realtime_manager = getattr(app.state, "realtime_manager", None)
    owns_realtime_manager = realtime_manager is None

    if owns_realtime_manager:
        pubsub_redis = getattr(app.state, "pubsub_redis", None)
        realtime_manager = RealtimeManager(
            settings,
            cache_manager.client,
            pubsub_redis=pubsub_redis,
        )
        await realtime_manager.start()
        app.state.realtime_manager = realtime_manager

    app.state.realtime_service = RealtimeService(
        realtime_manager=realtime_manager,
        db_manager=db_manager,
        auth_service=AuthService(settings, app.state.cache_service),
        channel_service=ChannelService(),
        board_service=BoardService(event_publisher=realtime_manager.publisher),
        document_service=DocumentService(event_publisher=realtime_manager.publisher),
    )

    yield  # Application runs here

    # ── SHUTDOWN ──
    logger.info("application_shutting_down")
    if owns_realtime_manager:
        await realtime_manager.stop()
    if owns_cache_manager:
        await cache_manager.disconnect()
    if owns_db_manager:
        await db_manager.disconnect()


def create_app(settings: Settings | None = None) -> FastAPI:
    """
    Application factory pattern.

    Why factory instead of module-level `app = FastAPI()`?
    - Testability: tests inject different settings
    - Multiple app instances (e.g., Celery worker vs API server)
    - Avoids import-time side effects
    """
    if settings is None:
        settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Real-time collaboration platform API",
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        openapi_url="/openapi.json" if not settings.is_production else None,
        lifespan=lifespan,
    )

    app.state.settings = settings

    register_exception_handlers(app)

    register_middleware(app, settings)

    setup_metrics(app, settings)

    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    app.include_router(ws_router)

    return app


# Uvicorn entry point: `uvicorn app.main:app`
app = create_app()
