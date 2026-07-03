"""Card domain entity (Trello card)."""

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Card:
    id: UUID
    board_id: UUID
    list_id: UUID
    workspace_id: UUID
    title: str
    description: str | None
    position: int
    due_date: date | None
    labels: tuple[str, ...]
    assignee_ids: tuple[UUID, ...]
    created_by: UUID
    version: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
