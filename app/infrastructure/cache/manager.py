"""
Redis connection pool lifecycle manager.

Node.js equivalent: `ioredis` instance with lazyConnect + quit on shutdown.
"""

from redis.asyncio import ConnectionPool, Redis

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class CacheManager:
    """
    Owns the async Redis client and connection pool.

    Why a dedicated manager (not raw Redis in routes)?
    - Explicit connect/disconnect in lifespan
    - Health checks for readiness probes
    - Injectable fake client in tests (fakeredis)
    """

    def __init__(self, settings: Settings, redis_client: Redis | None = None) -> None:
        self._settings = settings
        self._owns_client = redis_client is None
        self._pool: ConnectionPool | None = None

        if redis_client is not None:
            self._redis = redis_client
        else:
            self._pool = ConnectionPool.from_url(
                settings.redis_url,
                max_connections=settings.redis_max_connections,
                decode_responses=True,
            )
            self._redis = Redis(connection_pool=self._pool)

    @property
    def client(self) -> Redis:
        return self._redis

    async def connect(self) -> None:
        """Verify Redis connectivity at startup (fail fast)."""
        await self._redis.ping()
        logger.info("redis_connected", url=self._safe_url())

    async def disconnect(self) -> None:
        """Close connections gracefully on shutdown."""
        if self._owns_client:
            await self._redis.aclose()
            if self._pool is not None:
                await self._pool.aclose()
        logger.info("redis_disconnected")

    async def health_check(self) -> bool:
        """Lightweight PING for readiness probes."""
        try:
            response = await self._redis.ping()
            return response is True or response == "PONG"
        except Exception:
            logger.exception("redis_health_check_failed")
            return False

    def _safe_url(self) -> str:
        """Log host:port without credentials."""
        return self._settings.redis_url.split("@")[-1]
