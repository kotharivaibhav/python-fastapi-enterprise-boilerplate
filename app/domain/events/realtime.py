"""Real-time event schemas broadcast over WebSocket + Redis Pub/Sub."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.domain.entities.card import Card
from app.domain.entities.document import Document
from app.domain.entities.document_block import DocumentBlock
from app.domain.entities.message import Message


class RealtimeEventType(StrEnum):
    MESSAGE_CREATED = "message.created"
    CARD_MOVED = "card.moved"
    DOCUMENT_UPDATED = "document.updated"
    TYPING = "typing"
    SUBSCRIBED = "subscribed"
    ERROR = "error"


class RealtimeRoomType(StrEnum):
    CHANNEL = "channel"
    BOARD = "board"
    DOCUMENT = "document"


class RealtimeEvent(BaseModel):
    """Envelope published to Redis and pushed to WebSocket clients."""

    event: RealtimeEventType
    room_type: RealtimeRoomType
    room_id: UUID
    data: dict[str, Any]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def to_json(self) -> str:
        return self.model_dump_json()

    @property
    def room_key(self) -> str:
        return f"{self.room_type.value}:{self.room_id}"


class RealtimeEventBuilder:
    """Factory helpers — keeps serialization logic out of services."""

    @staticmethod
    def message_created(message: Message) -> RealtimeEvent:
        return RealtimeEvent(
            event=RealtimeEventType.MESSAGE_CREATED,
            room_type=RealtimeRoomType.CHANNEL,
            room_id=message.channel_id,
            data={
                "id": str(message.id),
                "channel_id": str(message.channel_id),
                "workspace_id": str(message.workspace_id),
                "author_id": str(message.author_id),
                "content": message.content,
                "parent_id": str(message.parent_id) if message.parent_id else None,
                "metadata": message.metadata,
                "created_at": message.created_at.isoformat(),
            },
        )

    @staticmethod
    def card_moved(
        card: Card,
        *,
        previous_list_id: UUID,
        moved_by: UUID,
    ) -> RealtimeEvent:
        return RealtimeEvent(
            event=RealtimeEventType.CARD_MOVED,
            room_type=RealtimeRoomType.BOARD,
            room_id=card.board_id,
            data={
                "card_id": str(card.id),
                "board_id": str(card.board_id),
                "workspace_id": str(card.workspace_id),
                "list_id": str(card.list_id),
                "previous_list_id": str(previous_list_id),
                "position": card.position,
                "version": card.version,
                "moved_by": str(moved_by),
                "updated_at": card.updated_at.isoformat(),
            },
        )

    @staticmethod
    def document_updated(
        document: Document,
        *,
        change_type: str,
        updated_by: UUID,
        block: DocumentBlock | None = None,
    ) -> RealtimeEvent:
        data: dict[str, Any] = {
            "document_id": str(document.id),
            "workspace_id": str(document.workspace_id),
            "title": document.title,
            "version": document.version,
            "change_type": change_type,
            "updated_by": str(updated_by),
            "updated_at": document.updated_at.isoformat(),
        }
        if block is not None:
            data["block"] = {
                "id": str(block.id),
                "parent_id": str(block.parent_id) if block.parent_id else None,
                "block_type": block.block_type.value,
                "content": block.content,
                "position": block.position,
                "version": block.version,
            }
        return RealtimeEvent(
            event=RealtimeEventType.DOCUMENT_UPDATED,
            room_type=RealtimeRoomType.DOCUMENT,
            room_id=document.id,
            data=data,
        )

    @staticmethod
    def typing(
        *,
        room_type: RealtimeRoomType,
        room_id: UUID,
        user_id: UUID,
        is_typing: bool,
    ) -> RealtimeEvent:
        return RealtimeEvent(
            event=RealtimeEventType.TYPING,
            room_type=room_type,
            room_id=room_id,
            data={"user_id": str(user_id), "is_typing": is_typing},
        )

    @staticmethod
    def subscribed(room_type: RealtimeRoomType, room_id: UUID) -> RealtimeEvent:
        return RealtimeEvent(
            event=RealtimeEventType.SUBSCRIBED,
            room_type=room_type,
            room_id=room_id,
            data={"room_type": room_type.value, "room_id": str(room_id)},
        )

    @staticmethod
    def error(message: str) -> RealtimeEvent:
        return RealtimeEvent(
            event=RealtimeEventType.ERROR,
            room_type=RealtimeRoomType.CHANNEL,
            room_id=UUID(int=0),
            data={"message": message},
        )
