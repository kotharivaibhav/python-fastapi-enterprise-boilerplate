"""Workspace domain entity."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Workspace:
    """
    A tenant boundary — all channels, boards, and docs belong to a workspace.

    Node.js equivalent: Organization/Team in Slack, Workspace in Notion.
    """

    id: UUID
    name: str
    slug: str
    description: str | None
    owner_id: UUID
    is_active: bool
    created_at: datetime
