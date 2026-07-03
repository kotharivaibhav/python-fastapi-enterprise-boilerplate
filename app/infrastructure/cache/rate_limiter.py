"""
Redis-backed fixed-window rate limiter.

Node.js equivalent: express-rate-limit with Redis store.
"""

import time

from redis.asyncio import Redis

from app.core.config import Settings
from app.infrastructure.cache.keys import CacheKeys


class RateLimiter:
    """
    Fixed-window counter per client identifier.

    Why fixed window over sliding window?
    - Simpler, fewer Redis commands, good enough for API protection
    - Sliding window is more precise but costs more Redis ops at scale
    """

    def __init__(self, redis: Redis, settings: Settings) -> None:
        self._redis = redis
        self._settings = settings
        self._keys = CacheKeys(settings.redis_key_prefix)

    @property
    def limit(self) -> int:
        return self._settings.rate_limit_requests

    @property
    def window_seconds(self) -> int:
        return self._settings.rate_limit_window_seconds

    async def is_allowed(self, identifier: str) -> tuple[bool, int, int]:
        """
        Check and increment the counter for an identifier.

        Returns: (allowed, remaining, retry_after_seconds)
        """
        window_start = int(time.time()) // self.window_seconds
        key = self._keys.rate_limit(identifier, window_start)

        count = await self._redis.incr(key)
        if count == 1:
            await self._redis.expire(key, self.window_seconds)

        remaining = max(self.limit - int(count), 0)
        retry_after = self.window_seconds - (int(time.time()) % self.window_seconds)

        if int(count) > self.limit:
            return False, 0, retry_after
        return True, remaining, retry_after
