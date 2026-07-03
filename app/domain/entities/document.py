"""Document domain entity (Notion page)."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Document:
    id: UUID
    workspace_id: UUID
    title: str
    created_by: UUID
    version: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
