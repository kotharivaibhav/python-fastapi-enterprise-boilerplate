"""
Workspace use cases — multi-tenant isolation and RBAC.

Every method enforces tenant boundaries:
  1. Verify workspace exists
  2. Verify caller is a member
  3. Verify caller has required role
"""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.interfaces.workspace_repository import WorkspaceRepositoryProtocol
from app.core.utils import slugify, unique_slug
from app.domain.entities.user import User
from app.domain.entities.workspace import Workspace
from app.domain.entities.workspace_member import WorkspaceMember
from app.domain.enums.role import Role
from app.domain.exceptions import (
    CannotRemoveOwnerError,
    InsufficientPermissionError,
    MemberAlreadyExistsError,
    MemberNotFoundError,
    WorkspaceAccessDeniedError,
    WorkspaceNotFoundError,
)
from app.infrastructure.cache.service import CacheService
from app.infrastructure.database.repositories.user_repository import UserRepository
from app.infrastructure.database.repositories.workspace_repository import WorkspaceRepository

_ADMIN_ROLES = {Role.ADMIN}


class WorkspaceService:
    """Orchestrates workspace CRUD and membership with tenant isolation."""

    def __init__(
        self,
        cache: CacheService,
        workspace_repository: WorkspaceRepositoryProtocol | None = None,
        user_repository: UserRepository | None = None,
    ) -> None:
        self._cache = cache
        self._workspaces = workspace_repository or WorkspaceRepository()
        self._users = user_repository or UserRepository()

    async def create_workspace(
        self,
        session: AsyncSession,
        *,
        actor: User,
        name: str,
        description: str | None = None,
    ) -> Workspace:
        """Create a workspace and add the creator as ADMIN."""
        slug = slugify(name)
        if await self._workspaces.slug_exists(session, slug):
            slug = unique_slug(slug)

        workspace = await self._workspaces.create(
            session,
            name=name.strip(),
            slug=slug,
            description=description,
            owner_id=actor.id,
        )
        await self._workspaces.add_member(
            session,
            workspace_id=workspace.id,
            user_id=actor.id,
            role=Role.ADMIN,
        )
        await self._invalidate_workspace_cache(workspace.id)
        return workspace

    async def list_my_workspaces(
        self,
        session: AsyncSession,
        *,
        actor: User,
    ) -> list[Workspace]:
        """List all active workspaces the user belongs to."""
        return await self._workspaces.list_for_user(session, actor.id)

    async def get_workspace(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        actor: User,
    ) -> Workspace:
        """Get workspace details — requires membership."""
        await self._require_membership(session, workspace_id, actor.id)
        workspace = await self._get_workspace_or_404(session, workspace_id)
        return workspace

    async def update_workspace(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        actor: User,
        name: str | None = None,
        description: str | None = None,
    ) -> Workspace:
        """Update workspace metadata — ADMIN only."""
        membership = await self._require_membership(session, workspace_id, actor.id)
        self._require_role(membership, _ADMIN_ROLES)

        updated = await self._workspaces.update(
            session,
            workspace_id,
            name=name.strip() if name else None,
            description=description,
        )
        if updated is None:
            raise WorkspaceNotFoundError("Workspace not found")

        await self._invalidate_workspace_cache(workspace_id)
        return updated

    async def delete_workspace(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        actor: User,
    ) -> None:
        """Soft-delete workspace — owner or ADMIN."""
        workspace = await self._get_workspace_or_404(session, workspace_id)
        membership = await self._require_membership(session, workspace_id, actor.id)

        if actor.id != workspace.owner_id and membership.role not in _ADMIN_ROLES:
            raise InsufficientPermissionError(
                "Only the owner or an admin can delete this workspace"
            )

        await self._workspaces.deactivate(session, workspace_id)
        await self._invalidate_workspace_cache(workspace_id)

    async def list_members(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        actor: User,
    ) -> list[WorkspaceMember]:
        """List workspace members — any member can view."""
        await self._require_membership(session, workspace_id, actor.id)
        cache_key = self._cache.keys.workspace_members(workspace_id)
        cached = await self._cache.get(cache_key)
        if cached is not None:
            return [self._member_from_cache(item) for item in cached]

        members = await self._workspaces.list_members(session, workspace_id)
        await self._cache.set(
            cache_key,
            [self._member_to_cache(member) for member in members],
            ttl=120,
        )
        return members

    async def add_member(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        actor: User,
        email: str,
        role: Role = Role.MEMBER,
    ) -> WorkspaceMember:
        """Add an existing user to the workspace — ADMIN only."""
        membership = await self._require_membership(session, workspace_id, actor.id)
        self._require_role(membership, _ADMIN_ROLES)

        user = await self._users.get_by_email(session, email)
        if user is None:
            raise MemberNotFoundError("No user found with that email address")

        existing = await self._workspaces.get_membership(session, workspace_id, user.id)
        if existing is not None:
            raise MemberAlreadyExistsError("User is already a member of this workspace")

        member = await self._workspaces.add_member(
            session,
            workspace_id=workspace_id,
            user_id=user.id,
            role=role,
        )
        await self._invalidate_workspace_cache(workspace_id)
        return member

    async def update_member_role(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        actor: User,
        member_user_id: UUID,
        role: Role,
    ) -> WorkspaceMember:
        """Change a member's workspace role — ADMIN only."""
        membership = await self._require_membership(session, workspace_id, actor.id)
        self._require_role(membership, _ADMIN_ROLES)

        updated = await self._workspaces.update_member_role(
            session, workspace_id, member_user_id, role
        )
        if updated is None:
            raise MemberNotFoundError("Member not found in this workspace")

        await self._invalidate_workspace_cache(workspace_id)
        return updated

    async def remove_member(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        actor: User,
        member_user_id: UUID,
    ) -> None:
        """Remove a member from the workspace — ADMIN only, cannot remove owner."""
        workspace = await self._get_workspace_or_404(session, workspace_id)
        membership = await self._require_membership(session, workspace_id, actor.id)
        self._require_role(membership, _ADMIN_ROLES)

        if member_user_id == workspace.owner_id:
            raise CannotRemoveOwnerError("Cannot remove the workspace owner")

        removed = await self._workspaces.remove_member(session, workspace_id, member_user_id)
        if not removed:
            raise MemberNotFoundError("Member not found in this workspace")

        await self._invalidate_workspace_cache(workspace_id)

    async def _get_workspace_or_404(
        self,
        session: AsyncSession,
        workspace_id: UUID,
    ) -> Workspace:
        workspace = await self._workspaces.get_by_id(session, workspace_id)
        if workspace is None:
            raise WorkspaceNotFoundError("Workspace not found")
        return workspace

    async def _require_membership(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
    ) -> WorkspaceMember:
        """Tenant isolation gate — every workspace operation calls this."""
        workspace = await self._workspaces.get_by_id(session, workspace_id)
        if workspace is None:
            raise WorkspaceNotFoundError("Workspace not found")

        membership = await self._workspaces.get_membership(session, workspace_id, user_id)
        if membership is None:
            raise WorkspaceAccessDeniedError("You do not have access to this workspace")
        return membership

    @staticmethod
    def _require_role(membership: WorkspaceMember, allowed: set[Role]) -> None:
        if membership.role not in allowed:
            raise InsufficientPermissionError("Insufficient permissions for this action")

    async def _invalidate_workspace_cache(self, workspace_id: UUID) -> None:
        await self._cache.delete(
            self._cache.keys.workspace(workspace_id),
            self._cache.keys.workspace_members(workspace_id),
        )

    @staticmethod
    def _member_to_cache(member: WorkspaceMember) -> dict[str, str]:
        return {
            "id": str(member.id),
            "workspace_id": str(member.workspace_id),
            "user_id": str(member.user_id),
            "role": member.role.value,
            "joined_at": member.joined_at.isoformat(),
        }

    @staticmethod
    def _member_from_cache(data: dict[str, str]) -> WorkspaceMember:
        from datetime import datetime

        return WorkspaceMember(
            id=UUID(data["id"]),
            workspace_id=UUID(data["workspace_id"]),
            user_id=UUID(data["user_id"]),
            role=Role(data["role"]),
            joined_at=datetime.fromisoformat(data["joined_at"]),
        )
