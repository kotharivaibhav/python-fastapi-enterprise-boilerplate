"""No-op event publisher for tests and environments without real-time."""

from app.domain.events.realtime import RealtimeEvent


class NoOpEventPublisher:
    async def publish(self, event: RealtimeEvent) -> None:
        return None
