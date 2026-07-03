"""Redis Pub/Sub event publisher."""

from collections.abc import Awaitable, Callable

from redis.asyncio import Redis

from app.core.config import Settings
from app.domain.events.realtime import RealtimeEvent
from app.infrastructure.realtime.keys import RealtimeKeys

LocalBroadcast = Callable[[str, str], Awaitable[None]]
MarkLoopback = Callable[[str], None]


class RedisEventPublisher:
    """Publish real-time events to Redis for cross-instance fan-out."""

    def __init__(
        self,
        redis: Redis,
        settings: Settings,
        *,
        local_broadcast: LocalBroadcast | None = None,
        mark_loopback: MarkLoopback | None = None,
    ) -> None:
        self._redis = redis
        self._keys = RealtimeKeys(settings.redis_key_prefix)
        self._local_broadcast = local_broadcast
        self._mark_loopback = mark_loopback

    async def publish(self, event: RealtimeEvent) -> None:
        channel = self._keys.event_channel(event.room_type, event.room_id)
        payload = event.to_json()
        if self._mark_loopback is not None:
            self._mark_loopback(payload)
        if self._local_broadcast is not None:
            await self._local_broadcast(event.room_key, payload)
        await self._redis.publish(channel, payload)
