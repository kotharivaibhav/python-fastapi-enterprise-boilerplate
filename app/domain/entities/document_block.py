"""Document block domain entity — nested Notion-style content block."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from app.domain.enums.block_type import BlockType


@dataclass(frozen=True, slots=True)
class DocumentBlock:
    id: UUID
    document_id: UUID
    workspace_id: UUID
    parent_id: UUID | None
    block_type: BlockType
    content: dict[str, Any]
    position: int
    created_by: UUID
    version: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
