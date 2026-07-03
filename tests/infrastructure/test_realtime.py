"""Redis Pub/Sub real-time infrastructure tests."""

import asyncio
import json
from uuid import uuid4

import fakeredis.aioredis
import pytest

from app.core.config import AppEnvironment, Settings
from app.domain.events.realtime import RealtimeEventBuilder, RealtimeRoomType
from app.infrastructure.realtime.manager import RealtimeManager
from app.infrastructure.realtime.publisher import RedisEventPublisher


@pytest.fixture
def realtime_settings() -> Settings:
    return Settings(
        app_env=AppEnvironment.TESTING,
        secret_key="test-secret-key-with-32-chars-min",
        redis_key_prefix="collabforge-pubsub-test",
    )


@pytest.mark.asyncio
async def test_pubsub_delivers_event_to_listener(realtime_settings: Settings) -> None:
    server = fakeredis.FakeServer()
    publish_redis = fakeredis.aioredis.FakeRedis(server=server, decode_responses=True)
    pubsub_redis = fakeredis.aioredis.FakeRedis(server=server, decode_responses=True)

    manager = RealtimeManager(
        realtime_settings,
        publish_redis,
        pubsub_redis=pubsub_redis,
    )
    await manager.start()

    room_id = uuid4()
    room_key = f"channel:{room_id}"
    received = asyncio.get_running_loop().create_future()

    original_broadcast = manager.connections.broadcast_to_room

    async def patched_broadcast(key: str, payload: str) -> None:
        await original_broadcast(key, payload)
        if key == room_key and not received.done():
            received.set_result(payload)

    manager.connections.broadcast_to_room = patched_broadcast  # type: ignore[method-assign]
    await manager.subscribe_room(room_key)
    await asyncio.sleep(0.05)

    publisher = RedisEventPublisher(publish_redis, realtime_settings)
    event = RealtimeEventBuilder.typing(
        room_type=RealtimeRoomType.CHANNEL,
        room_id=room_id,
        user_id=uuid4(),
        is_typing=True,
    )
    await publisher.publish(event)

    payload = await asyncio.wait_for(received, timeout=2.0)
    data = json.loads(payload)
    assert data["event"] == "typing"
    assert data["data"]["is_typing"] is True

    await manager.stop()
