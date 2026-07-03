"""
In-memory WebSocket connection registry (per server instance).

Node.js equivalent: Socket.io room map on a single Node process.
Redis Pub/Sub bridges multiple instances.
"""

from dataclasses import dataclass, field

from fastapi import WebSocket
from starlette.websockets import WebSocketState

from app.core.logging import get_logger
from app.core.metrics import record_websocket_connections
from app.domain.entities.user import User

logger = get_logger(__name__)


@dataclass(eq=False)
class WebSocketConnection:
    websocket: WebSocket
    user: User
    subscribed_rooms: set[str] = field(default_factory=set)

    def __hash__(self) -> int:
        return id(self)


class ConnectionManager:
    """Track local WebSocket connections grouped by room."""

    def __init__(self) -> None:
        self._rooms: dict[str, set[WebSocketConnection]] = {}
        self._connections: set[WebSocketConnection] = set()

    @property
    def connection_count(self) -> int:
        return len(self._connections)

    async def register(self, connection: WebSocketConnection) -> None:
        self._connections.add(connection)
        record_websocket_connections(self.connection_count)

    async def subscribe(self, connection: WebSocketConnection, room_key: str) -> None:
        connection.subscribed_rooms.add(room_key)
        self._rooms.setdefault(room_key, set()).add(connection)
        logger.debug("ws_subscribed", room_key=room_key, user_id=str(connection.user.id))

    def room_size(self, room_key: str) -> int:
        return len(self._rooms.get(room_key, set()))

    async def unsubscribe(self, connection: WebSocketConnection, room_key: str) -> None:
        connection.subscribed_rooms.discard(room_key)
        room = self._rooms.get(room_key)
        if room:
            room.discard(connection)
            if not room:
                del self._rooms[room_key]

    async def disconnect(self, connection: WebSocketConnection) -> None:
        for room_key in list(connection.subscribed_rooms):
            await self.unsubscribe(connection, room_key)
        self._connections.discard(connection)
        record_websocket_connections(self.connection_count)
        logger.debug("ws_disconnected", user_id=str(connection.user.id))

    async def broadcast_to_room(self, room_key: str, payload: str) -> None:
        """Send a JSON payload to every local connection in a room."""
        connections = list(self._rooms.get(room_key, set()))
        for connection in connections:
            await self._send(connection, payload)

    async def send_to_connection(self, connection: WebSocketConnection, payload: str) -> None:
        await self._send(connection, payload)

    async def _send(self, connection: WebSocketConnection, payload: str) -> None:
        ws = connection.websocket
        if ws.client_state != WebSocketState.CONNECTED:
            return
        try:
            await ws.send_text(payload)
        except Exception:
            logger.warning("ws_send_failed", user_id=str(connection.user.id))
            await self.disconnect(connection)
