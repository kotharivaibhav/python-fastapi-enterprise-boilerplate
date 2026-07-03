"""Channel repository."""

from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.channel import Channel
from app.domain.enums.channel_type import ChannelType
from app.infrastructure.database.models.channel import ChannelMemberModel, ChannelModel


class ChannelRepository:
    async def create(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        name: str,
        description: str | None,
        channel_type: ChannelType,
        created_by: UUID,
    ) -> Channel:
        model = ChannelModel(
            workspace_id=workspace_id,
            name=name.lower().strip(),
            description=description,
            channel_type=channel_type,
            created_by=created_by,
        )
        session.add(model)
        await session.flush()
        await session.refresh(model)
        return self._to_entity(model)

    async def get_by_id(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        channel_id: UUID,
    ) -> Channel | None:
        result = await session.execute(
            select(ChannelModel).where(
                ChannelModel.id == channel_id,
                ChannelModel.workspace_id == workspace_id,
                ChannelModel.is_active.is_(True),
            )
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def name_exists(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        name: str,
    ) -> bool:
        result = await session.execute(
            select(ChannelModel.id).where(
                ChannelModel.workspace_id == workspace_id,
                ChannelModel.name == name.lower().strip(),
                ChannelModel.is_active.is_(True),
            )
        )
        return result.scalar_one_or_none() is not None

    async def list_for_workspace(
        self,
        session: AsyncSession,
        workspace_id: UUID,
    ) -> list[Channel]:
        result = await session.execute(
            select(ChannelModel)
            .where(
                ChannelModel.workspace_id == workspace_id,
                ChannelModel.is_active.is_(True),
            )
            .order_by(ChannelModel.created_at.asc())
        )
        return [self._to_entity(model) for model in result.scalars().all()]

    async def deactivate(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        channel_id: UUID,
    ) -> bool:
        result = await session.execute(
            update(ChannelModel)
            .where(
                ChannelModel.id == channel_id,
                ChannelModel.workspace_id == workspace_id,
                ChannelModel.is_active.is_(True),
            )
            .values(is_active=False)
        )
        return result.rowcount > 0

    async def add_member(
        self,
        session: AsyncSession,
        *,
        channel_id: UUID,
        user_id: UUID,
    ) -> None:
        session.add(ChannelMemberModel(channel_id=channel_id, user_id=user_id))
        await session.flush()

    async def is_member(
        self,
        session: AsyncSession,
        channel_id: UUID,
        user_id: UUID,
    ) -> bool:
        result = await session.execute(
            select(ChannelMemberModel.id).where(
                ChannelMemberModel.channel_id == channel_id,
                ChannelMemberModel.user_id == user_id,
            )
        )
        return result.scalar_one_or_none() is not None

    @staticmethod
    def _to_entity(model: ChannelModel) -> Channel:
        return Channel(
            id=model.id,
            workspace_id=model.workspace_id,
            name=model.name,
            description=model.description,
            channel_type=model.channel_type,
            created_by=model.created_by,
            is_active=model.is_active,
            created_at=model.created_at,
        )
