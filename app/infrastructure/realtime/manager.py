"""
Real-time manager — Redis Pub/Sub listener + local WebSocket fan-out.

Node.js equivalent: Socket.io Redis adapter (pub/sub between Node processes).
"""

import asyncio
from contextlib import suppress
from uuid import UUID

from redis.asyncio import Redis

from app.core.config import Settings
from app.core.logging import get_logger
from app.domain.events.realtime import RealtimeRoomType
from app.infrastructure.realtime.connection_manager import ConnectionManager
from app.infrastructure.realtime.keys import RealtimeKeys
from app.infrastructure.realtime.publisher import RedisEventPublisher

logger = get_logger(__name__)


class RealtimeManager:
    """
    Owns the Pub/Sub listener and local connection registry.

    Subscribes to Redis channels lazily when the first local WebSocket joins a room.
    """

    def __init__(
        self,
        settings: Settings,
        redis: Redis,
        *,
        pubsub_redis: Redis | None = None,
    ) -> None:
        self._settings = settings
        self._keys = RealtimeKeys(settings.redis_key_prefix)
        self._connections = ConnectionManager()
        self._loopback_guard: set[str] = set()
        self._publisher = RedisEventPublisher(
            redis,
            settings,
            local_broadcast=self._connections.broadcast_to_room,
            mark_loopback=self._loopback_guard.add,
        )
        self._pubsub_redis = pubsub_redis or Redis.from_url(
            settings.redis_url,
            decode_responses=True,
        )
        self._owns_pubsub_redis = pubsub_redis is None
        self._pubsub = self._pubsub_redis.pubsub()
        self._redis_channels: set[str] = set()
        self._listener_task: asyncio.Task[None] | None = None

    @property
    def publisher(self) -> RedisEventPublisher:
        return self._publisher

    @property
    def connections(self) -> ConnectionManager:
        return self._connections

    async def start(self) -> None:
        pattern = self._keys.event_pattern()
        await self._pubsub.psubscribe(pattern)
        self._redis_channels.add(pattern)
        self._listener_task = asyncio.create_task(self._listen(), name="realtime-pubsub")
        logger.info("realtime_manager_started")

    async def stop(self) -> None:
        if self._listener_task is not None:
            self._listener_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._listener_task
            self._listener_task = None
        await self._pubsub.aclose()
        if self._owns_pubsub_redis:
            await self._pubsub_redis.aclose()
        logger.info("realtime_manager_stopped")

    async def subscribe_room(self, room_key: str) -> None:
        """Track a room for local WebSocket fan-out (Redis uses pattern subscription)."""
        channel = self._room_key_to_channel(room_key)
        if channel in self._redis_channels:
            return
        self._redis_channels.add(channel)
        logger.debug("realtime_redis_subscribed", channel=channel)

    async def unsubscribe_room(self, room_key: str) -> None:
        """Stop tracking a room when no local WebSocket connections remain."""
        if self._connections.room_size(room_key) > 0:
            return
        channel = self._room_key_to_channel(room_key)
        if channel not in self._redis_channels:
            return
        self._redis_channels.discard(channel)
        logger.debug("realtime_redis_unsubscribed", channel=channel)

    async def _listen(self) -> None:
        try:
            async for message in self._pubsub.listen():
                if message["type"] not in ("message", "pmessage"):
                    continue
                channel = message["channel"]
                if isinstance(channel, bytes):
                    channel = channel.decode()
                room_key = RealtimeKeys.parse_room_key(channel)
                if room_key is None:
                    continue
                payload = message["data"]
                if isinstance(payload, bytes):
                    payload = payload.decode()
                if payload in self._loopback_guard:
                    self._loopback_guard.discard(payload)
                    continue
                await self._connections.broadcast_to_room(room_key, payload)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("realtime_pubsub_listener_failed")

    def _room_key_to_channel(self, room_key: str) -> str:
        room_type_str, room_id_str = room_key.split(":", 1)
        return self._keys.event_channel(
            RealtimeRoomType(room_type_str),
            UUID(room_id_str),
        )
