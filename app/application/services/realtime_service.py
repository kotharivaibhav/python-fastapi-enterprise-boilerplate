"""
Real-time collaboration service — WebSocket lifecycle and room subscriptions.

Business rules for who can join which room live here (not in the router).
"""

import json

from fastapi import WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.auth_service import AuthService
from app.application.services.board_service import BoardService
from app.application.services.channel_service import ChannelService
from app.application.services.document_service import DocumentService
from app.core.logging import get_logger
from app.domain.entities.user import User
from app.domain.events.realtime import RealtimeEventBuilder, RealtimeRoomType
from app.domain.exceptions import DomainError, InvalidTokenError
from app.infrastructure.database.manager import DatabaseManager
from app.infrastructure.realtime.connection_manager import ConnectionManager, WebSocketConnection
from app.infrastructure.realtime.manager import RealtimeManager
from app.websocket.schemas import ClientAction, ClientMessage

logger = get_logger(__name__)


class RealtimeService:
    """Orchestrates WebSocket connections, subscriptions, and typing indicators."""

    def __init__(
        self,
        realtime_manager: RealtimeManager,
        db_manager: DatabaseManager,
        auth_service: AuthService,
        channel_service: ChannelService,
        board_service: BoardService,
        document_service: DocumentService,
    ) -> None:
        self._manager = realtime_manager
        self._db_manager = db_manager
        self._auth = auth_service
        self._channels = channel_service
        self._boards = board_service
        self._documents = document_service

    @property
    def connections(self) -> ConnectionManager:
        return self._manager.connections

    async def handle_websocket(self, websocket: WebSocket, token: str) -> None:
        await websocket.accept()

        try:
            user = await self._authenticate(token)
        except InvalidTokenError:
            await websocket.close(code=4401, reason="Invalid or expired token")
            return

        connection = WebSocketConnection(websocket=websocket, user=user)
        await self._manager.connections.register(connection)
        logger.info("ws_connected", user_id=str(user.id))

        try:
            while True:
                raw = await websocket.receive_text()
                await self._handle_client_message(connection, raw)
        except WebSocketDisconnect:
            logger.info("ws_client_disconnected", user_id=str(user.id))
        finally:
            rooms = list(connection.subscribed_rooms)
            await self._manager.connections.disconnect(connection)
            for room_key in rooms:
                await self._manager.unsubscribe_room(room_key)

    async def _authenticate(self, token: str) -> User:
        async with self._db_manager.session_factory() as session:
            return await self._auth.get_current_user(session, token)

    async def _handle_client_message(self, connection: WebSocketConnection, raw: str) -> None:
        try:
            message = ClientMessage.model_validate_json(raw)
        except (ValidationError, json.JSONDecodeError) as exc:
            await self._send_error(connection, f"Invalid message format: {exc}")
            return

        room_key = f"{message.room_type.value}:{message.room_id}"

        if message.action == ClientAction.SUBSCRIBE:
            await self._subscribe(connection, message, room_key)
        elif message.action == ClientAction.UNSUBSCRIBE:
            await self._manager.connections.unsubscribe(connection, room_key)
            await self._manager.unsubscribe_room(room_key)
        elif message.action == ClientAction.TYPING:
            await self._handle_typing(connection, message)

    async def _subscribe(
        self,
        connection: WebSocketConnection,
        message: ClientMessage,
        room_key: str,
    ) -> None:
        assert message.workspace_id is not None

        try:
            async with self._db_manager.session_factory() as session:
                await self._verify_room_access(
                    session,
                    connection.user,
                    message.room_type,
                    message.workspace_id,
                    message.room_id,
                )
        except DomainError as exc:
            await self._send_error(connection, str(exc))
            return

        await self._manager.connections.subscribe(connection, room_key)
        await self._manager.subscribe_room(room_key)
        ack = RealtimeEventBuilder.subscribed(message.room_type, message.room_id)
        await self._manager.connections.send_to_connection(connection, ack.to_json())

    async def _handle_typing(self, connection: WebSocketConnection, message: ClientMessage) -> None:
        assert message.workspace_id is not None
        room_key = f"{message.room_type.value}:{message.room_id}"

        if room_key not in connection.subscribed_rooms:
            await self._send_error(connection, "Subscribe to the room before sending typing events")
            return

        event = RealtimeEventBuilder.typing(
            room_type=message.room_type,
            room_id=message.room_id,
            user_id=connection.user.id,
            is_typing=message.is_typing,
        )
        await self._manager.publisher.publish(event)

    async def _verify_room_access(
        self,
        session: AsyncSession,
        user: User,
        room_type: RealtimeRoomType,
        workspace_id,
        room_id,
    ) -> None:
        if room_type == RealtimeRoomType.CHANNEL:
            await self._channels.get_channel(
                session,
                workspace_id=workspace_id,
                channel_id=room_id,
                actor=user,
            )
        elif room_type == RealtimeRoomType.BOARD:
            await self._boards.get_board(
                session,
                workspace_id=workspace_id,
                board_id=room_id,
                actor=user,
            )
        else:
            await self._documents.get_document(
                session,
                workspace_id=workspace_id,
                document_id=room_id,
                actor=user,
            )

    async def _send_error(self, connection: WebSocketConnection, message: str) -> None:
        event = RealtimeEventBuilder.error(message)
        await self._manager.connections.send_to_connection(connection, event.to_json())
