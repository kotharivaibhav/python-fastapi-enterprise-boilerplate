"""Real-time infrastructure: Redis Pub/Sub and WebSocket connection management."""

from app.infrastructure.realtime.manager import RealtimeManager
from app.infrastructure.realtime.noop import NoOpEventPublisher

__all__ = ["NoOpEventPublisher", "RealtimeManager"]
