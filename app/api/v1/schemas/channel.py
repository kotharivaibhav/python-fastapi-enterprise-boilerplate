"""Channel and message API schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.domain.enums.channel_type import ChannelType


class CreateChannelRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9\-_]+$")
    description: str | None = Field(default=None, max_length=2000)
    channel_type: ChannelType = ChannelType.PUBLIC


class ChannelResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    name: str
    description: str | None
    channel_type: ChannelType
    created_by: UUID
    is_active: bool
    created_at: datetime


class CreateMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=10_000)
    parent_id: UUID | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class MessageResponse(BaseModel):
    id: UUID
    channel_id: UUID
    workspace_id: UUID
    author_id: UUID
    content: str
    parent_id: UUID | None
    metadata: dict[str, Any]
    is_edited: bool
    is_deleted: bool
    created_at: datetime
    updated_at: datetime


class MessageListResponse(BaseModel):
    items: list[MessageResponse]
    next_cursor: str | None
    has_more: bool
