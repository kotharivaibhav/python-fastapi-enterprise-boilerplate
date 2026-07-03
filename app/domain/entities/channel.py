"""Channel domain entity."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.enums.channel_type import ChannelType


@dataclass(frozen=True, slots=True)
class Channel:
    id: UUID
    workspace_id: UUID
    name: str
    description: str | None
    channel_type: ChannelType
    created_by: UUID
    is_active: bool
    created_at: datetime
