"""Redis Pub/Sub channel key builders."""

from uuid import UUID

from app.domain.events.realtime import RealtimeRoomType


class RealtimeKeys:
    """Build consistent Pub/Sub channel names."""

    def __init__(self, prefix: str) -> None:
        self._prefix = prefix

    def event_channel(self, room_type: RealtimeRoomType, room_id: UUID) -> str:
        return f"{self._prefix}:events:{room_type.value}:{room_id}"

    def event_pattern(self) -> str:
        return f"{self._prefix}:events:*"

    @staticmethod
    def parse_room_key(channel: str) -> str | None:
        """
        Parse a Redis channel name into a local room key.

        collabforge:events:channel:<uuid> → channel:<uuid>
        """
        parts = channel.split(":")
        if len(parts) < 4 or parts[-3] != "events":
            return None
        return f"{parts[-2]}:{parts[-1]}"
