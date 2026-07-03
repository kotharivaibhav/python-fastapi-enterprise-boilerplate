"""Workspace repository port."""

from typing import Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.workspace import Workspace
from app.domain.entities.workspace_member import WorkspaceMember
from app.domain.enums.role import Role


class WorkspaceRepositoryProtocol(Protocol):
    async def create(
        self,
        session: AsyncSession,
        *,
        name: str,
        slug: str,
        description: str | None,
        owner_id: UUID,
    ) -> Workspace: ...

    async def get_by_id(self, session: AsyncSession, workspace_id: UUID) -> Workspace | None: ...

    async def get_by_slug(self, session: AsyncSession, slug: str) -> Workspace | None: ...

    async def slug_exists(self, session: AsyncSession, slug: str) -> bool: ...

    async def list_for_user(self, session: AsyncSession, user_id: UUID) -> list[Workspace]: ...

    async def update(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        *,
        name: str | None = None,
        description: str | None = None,
    ) -> Workspace | None: ...

    async def deactivate(self, session: AsyncSession, workspace_id: UUID) -> bool: ...

    async def add_member(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        user_id: UUID,
        role: Role,
    ) -> WorkspaceMember: ...

    async def get_membership(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
    ) -> WorkspaceMember | None: ...

    async def list_members(
        self,
        session: AsyncSession,
        workspace_id: UUID,
    ) -> list[WorkspaceMember]: ...

    async def update_member_role(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
        role: Role,
    ) -> WorkspaceMember | None: ...

    async def remove_member(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
    ) -> bool: ...
