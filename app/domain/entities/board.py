"""Board domain entity (Trello board)."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Board:
    id: UUID
    workspace_id: UUID
    name: str
    description: str | None
    created_by: UUID
    is_active: bool
    created_at: datetime
