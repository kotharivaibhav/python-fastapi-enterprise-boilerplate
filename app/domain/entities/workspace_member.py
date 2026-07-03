"""Workspace membership — links users to workspaces with a role."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.enums.role import Role


@dataclass(frozen=True, slots=True)
class WorkspaceMember:
    """
    Per-workspace role for a user.

    A user can be ADMIN in one workspace and GUEST in another.
    This is separate from the global User.role (platform-level).
    """

    id: UUID
    workspace_id: UUID
    user_id: UUID
    role: Role
    joined_at: datetime
