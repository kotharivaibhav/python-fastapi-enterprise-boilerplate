"""Event publisher protocol for real-time broadcasts."""

from typing import Protocol

from app.domain.events.realtime import RealtimeEvent


class EventPublisherProtocol(Protocol):
    async def publish(self, event: RealtimeEvent) -> None: ...
