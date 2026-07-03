"""Redis cache layer tests."""

import uuid

import pytest

from app.infrastructure.cache import CacheService


@pytest.mark.asyncio
async def test_cache_set_and_get(cache_service: CacheService) -> None:
    await cache_service.set("test:key", {"name": "Alice"}, ttl=60)
    result = await cache_service.get("test:key")
    assert result == {"name": "Alice"}


@pytest.mark.asyncio
async def test_cache_miss_returns_none(cache_service: CacheService) -> None:
    result = await cache_service.get("test:missing")
    assert result is None


@pytest.mark.asyncio
async def test_cache_delete(cache_service: CacheService) -> None:
    await cache_service.set("test:delete", "value")
    deleted = await cache_service.delete("test:delete")
    assert deleted == 1
    assert await cache_service.get("test:delete") is None


@pytest.mark.asyncio
async def test_cache_get_or_set_calls_factory_once(cache_service: CacheService) -> None:
    call_count = 0

    async def factory() -> dict[str, str]:
        nonlocal call_count
        call_count += 1
        return {"computed": "yes"}

    key = "test:get_or_set"
    first = await cache_service.get_or_set(key, factory, ttl=60)
    second = await cache_service.get_or_set(key, factory, ttl=60)

    assert first == {"computed": "yes"}
    assert second == {"computed": "yes"}
    assert call_count == 1


@pytest.mark.asyncio
async def test_cache_delete_by_pattern(cache_service: CacheService) -> None:
    user_id = uuid.uuid4()
    await cache_service.set(cache_service.keys.user(user_id), {"id": str(user_id)})
    nested_key = f"{cache_service.keys.user(user_id)}:sessions"
    await cache_service.set(nested_key, {"active": True})
    await cache_service.set(
        cache_service.keys.user_by_email("alice@test.com"),
        {"email": "alice@test.com"},
    )

    deleted = await cache_service.delete_by_pattern(
        cache_service.keys.user_pattern(user_id)
    )
    assert deleted >= 1
    assert await cache_service.get(nested_key) is None
    # Exact user key is not matched by the * pattern — still present until invalidate_user
    assert await cache_service.get(cache_service.keys.user(user_id)) is not None


@pytest.mark.asyncio
async def test_cache_invalidate_user(cache_service: CacheService) -> None:
    user_id = uuid.uuid4()
    await cache_service.set(cache_service.keys.user(user_id), {"id": str(user_id)})

    deleted = await cache_service.invalidate_user(user_id)
    assert deleted >= 1
    assert await cache_service.get(cache_service.keys.user(user_id)) is None
