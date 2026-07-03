"""
Cache-aside service — the primary interface for application code.

Node.js equivalent: a CacheService wrapping ioredis with get/set/del helpers.

Cache-aside pattern (most common):
    1. Read from cache
    2. On miss → read from DB → write to cache
    3. On write to DB → invalidate cache

Used by application services in Milestone 4+ (auth, workspaces, etc.).
"""

from collections.abc import Awaitable, Callable
from typing import Any, TypeVar
from uuid import UUID

from app.core.config import Settings
from app.core.logging import get_logger
from app.infrastructure.cache.keys import CacheKeys
from app.infrastructure.cache.manager import CacheManager
from app.infrastructure.cache.serializer import deserialize, serialize

logger = get_logger(__name__)

T = TypeVar("T")


class CacheService:
    """
    High-level cache operations with JSON serialization and TTL support.

    Application layer depends on THIS class, not raw Redis commands.
    That lets us swap Redis for Memcached or disable caching in tests.
    """

    def __init__(self, cache_manager: CacheManager, settings: Settings) -> None:
        self._redis = cache_manager.client
        self._default_ttl = settings.redis_default_ttl
        self.keys = CacheKeys(settings.redis_key_prefix)

    async def get(self, key: str) -> Any | None:
        """Return cached value or None on miss."""
        raw = await self._redis.get(key)
        if raw is None:
            logger.debug("cache_miss", key=key)
            return None
        logger.debug("cache_hit", key=key)
        return deserialize(raw)

    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        """Store value with TTL (seconds). Uses default TTL if not specified."""
        effective_ttl = ttl if ttl is not None else self._default_ttl
        await self._redis.set(key, serialize(value), ex=effective_ttl)
        logger.debug("cache_set", key=key, ttl=effective_ttl)

    async def delete(self, *keys: str) -> int:
        """Delete one or more keys. Returns count of keys removed."""
        if not keys:
            return 0
        deleted = await self._redis.delete(*keys)
        logger.debug("cache_delete", keys=list(keys), deleted=deleted)
        return int(deleted)

    async def delete_by_pattern(self, pattern: str) -> int:
        """
        Delete all keys matching a pattern.

        Uses SCAN (not KEYS) to avoid blocking Redis in production.
        """
        deleted = 0
        async for key in self._redis.scan_iter(match=pattern, count=100):
            deleted += await self._redis.delete(key)
        logger.debug("cache_delete_pattern", pattern=pattern, deleted=deleted)
        return deleted

    async def get_or_set(
        self,
        key: str,
        factory: Callable[[], Awaitable[T]],
        ttl: int | None = None,
    ) -> T:
        """
        Cache-aside: return cached value or compute, store, and return.

        Node.js equivalent:
            let val = await redis.get(key);
            if (!val) { val = await db.fetch(); await redis.setex(key, ttl, val); }
            return val;

        Python concept: Callable + Awaitable generics for type-safe factory.
        """
        cached = await self.get(key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        value = await factory()
        await self.set(key, value, ttl=ttl)
        return value

    async def invalidate_user(self, user_id: UUID) -> int:
        """
        Invalidate all cache entries for a user.

        Deletes the exact user key plus any nested keys (e.g. user:{id}:sessions).
        """
        deleted = await self.delete(self.keys.user(user_id))
        deleted += await self.delete_by_pattern(self.keys.user_pattern(user_id))
        return deleted
