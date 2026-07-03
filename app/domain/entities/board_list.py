"""Board list/column domain entity (Trello list)."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class BoardList:
    id: UUID
    board_id: UUID
    workspace_id: UUID
    name: str
    position: int
    is_active: bool
    created_at: datetime
