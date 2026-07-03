"""Workspace repository — SQLAlchemy implementation."""

from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.entities.workspace import Workspace
from app.domain.entities.workspace_member import WorkspaceMember
from app.domain.enums.role import Role
from app.infrastructure.database.models.workspace import WorkspaceModel
from app.infrastructure.database.models.workspace_member import WorkspaceMemberModel


class WorkspaceRepository:
    """Persistence adapter for workspaces and memberships."""

    async def create(
        self,
        session: AsyncSession,
        *,
        name: str,
        slug: str,
        description: str | None,
        owner_id: UUID,
    ) -> Workspace:
        model = WorkspaceModel(
            name=name,
            slug=slug,
            description=description,
            owner_id=owner_id,
        )
        session.add(model)
        await session.flush()
        await session.refresh(model)
        return self._to_workspace(model)

    async def get_by_id(self, session: AsyncSession, workspace_id: UUID) -> Workspace | None:
        result = await session.execute(
            select(WorkspaceModel).where(
                WorkspaceModel.id == workspace_id,
                WorkspaceModel.is_active.is_(True),
            )
        )
        model = result.scalar_one_or_none()
        return self._to_workspace(model) if model else None

    async def get_by_slug(self, session: AsyncSession, slug: str) -> Workspace | None:
        result = await session.execute(
            select(WorkspaceModel).where(
                WorkspaceModel.slug == slug,
                WorkspaceModel.is_active.is_(True),
            )
        )
        model = result.scalar_one_or_none()
        return self._to_workspace(model) if model else None

    async def slug_exists(self, session: AsyncSession, slug: str) -> bool:
        result = await session.execute(
            select(WorkspaceModel.id).where(WorkspaceModel.slug == slug)
        )
        return result.scalar_one_or_none() is not None

    async def list_for_user(self, session: AsyncSession, user_id: UUID) -> list[Workspace]:
        result = await session.execute(
            select(WorkspaceModel)
            .join(WorkspaceMemberModel, WorkspaceMemberModel.workspace_id == WorkspaceModel.id)
            .where(
                WorkspaceMemberModel.user_id == user_id,
                WorkspaceModel.is_active.is_(True),
            )
            .order_by(WorkspaceModel.created_at.desc())
        )
        return [self._to_workspace(model) for model in result.scalars().all()]

    async def update(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        *,
        name: str | None = None,
        description: str | None = None,
    ) -> Workspace | None:
        values: dict[str, object] = {}
        if name is not None:
            values["name"] = name
        if description is not None:
            values["description"] = description
        if not values:
            return await self.get_by_id(session, workspace_id)

        await session.execute(
            update(WorkspaceModel)
            .where(WorkspaceModel.id == workspace_id, WorkspaceModel.is_active.is_(True))
            .values(**values)
        )
        return await self.get_by_id(session, workspace_id)

    async def deactivate(self, session: AsyncSession, workspace_id: UUID) -> bool:
        result = await session.execute(
            update(WorkspaceModel)
            .where(WorkspaceModel.id == workspace_id, WorkspaceModel.is_active.is_(True))
            .values(is_active=False)
        )
        return result.rowcount > 0

    async def add_member(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        user_id: UUID,
        role: Role,
    ) -> WorkspaceMember:
        model = WorkspaceMemberModel(
            workspace_id=workspace_id,
            user_id=user_id,
            role=role,
        )
        session.add(model)
        await session.flush()
        await session.refresh(model)
        return self._to_member(model)

    async def get_membership(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
    ) -> WorkspaceMember | None:
        result = await session.execute(
            select(WorkspaceMemberModel).where(
                WorkspaceMemberModel.workspace_id == workspace_id,
                WorkspaceMemberModel.user_id == user_id,
            )
        )
        model = result.scalar_one_or_none()
        return self._to_member(model) if model else None

    async def list_members(
        self,
        session: AsyncSession,
        workspace_id: UUID,
    ) -> list[WorkspaceMember]:
        result = await session.execute(
            select(WorkspaceMemberModel)
            .where(WorkspaceMemberModel.workspace_id == workspace_id)
            .order_by(WorkspaceMemberModel.joined_at.asc())
        )
        return [self._to_member(model) for model in result.scalars().all()]

    async def update_member_role(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
        role: Role,
    ) -> WorkspaceMember | None:
        result = await session.execute(
            select(WorkspaceMemberModel).where(
                WorkspaceMemberModel.workspace_id == workspace_id,
                WorkspaceMemberModel.user_id == user_id,
            )
        )
        model = result.scalar_one_or_none()
        if model is None:
            return None
        model.role = role
        await session.flush()
        await session.refresh(model)
        return self._to_member(model)

    async def remove_member(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
    ) -> bool:
        result = await session.execute(
            select(WorkspaceMemberModel).where(
                WorkspaceMemberModel.workspace_id == workspace_id,
                WorkspaceMemberModel.user_id == user_id,
            )
        )
        model = result.scalar_one_or_none()
        if model is None:
            return False
        await session.delete(model)
        await session.flush()
        return True

    async def get_with_members(
        self,
        session: AsyncSession,
        workspace_id: UUID,
    ) -> WorkspaceModel | None:
        result = await session.execute(
            select(WorkspaceModel)
            .options(selectinload(WorkspaceModel.members))
            .where(WorkspaceModel.id == workspace_id, WorkspaceModel.is_active.is_(True))
        )
        return result.scalar_one_or_none()

    @staticmethod
    def _to_workspace(model: WorkspaceModel) -> Workspace:
        return Workspace(
            id=model.id,
            name=model.name,
            slug=model.slug,
            description=model.description,
            owner_id=model.owner_id,
            is_active=model.is_active,
            created_at=model.created_at,
        )

    @staticmethod
    def _to_member(model: WorkspaceMemberModel) -> WorkspaceMember:
        return WorkspaceMember(
            id=model.id,
            workspace_id=model.workspace_id,
            user_id=model.user_id,
            role=model.role,
            joined_at=model.joined_at,
        )
