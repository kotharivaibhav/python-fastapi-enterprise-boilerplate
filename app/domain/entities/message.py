"""Message domain entity."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Message:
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
