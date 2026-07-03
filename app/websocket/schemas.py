"""WebSocket client message schemas."""

from enum import StrEnum
from uuid import UUID

from typing import Self

from pydantic import BaseModel, model_validator

from app.domain.events.realtime import RealtimeRoomType


class ClientAction(StrEnum):
    SUBSCRIBE = "subscribe"
    UNSUBSCRIBE = "unsubscribe"
    TYPING = "typing"


class ClientMessage(BaseModel):
    action: ClientAction
    room_type: RealtimeRoomType
    room_id: UUID
    workspace_id: UUID | None = None
    is_typing: bool = False

    @model_validator(mode="after")
    def workspace_required_for_subscribe_and_typing(self) -> Self:
        needs_workspace = {ClientAction.SUBSCRIBE, ClientAction.TYPING}
        if self.action in needs_workspace and self.workspace_id is None:
            raise ValueError("workspace_id is required for subscribe and typing actions")
        return self
