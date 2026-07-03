"""Message repository with cursor pagination."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.message import Message
from app.infrastructure.database.models.message import MessageModel


class MessageRepository:
    async def create(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        channel_id: UUID,
        author_id: UUID,
        content: str,
        parent_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Message:
        model = MessageModel(
            workspace_id=workspace_id,
            channel_id=channel_id,
            author_id=author_id,
            content=content,
            parent_id=parent_id,
            message_metadata=metadata or {},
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
        message_id: UUID,
    ) -> Message | None:
        result = await session.execute(
            select(MessageModel).where(
                MessageModel.id == message_id,
                MessageModel.channel_id == channel_id,
                MessageModel.workspace_id == workspace_id,
                MessageModel.is_deleted.is_(False),
            )
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def list_channel_messages(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        channel_id: UUID,
        limit: int,
        cursor_created_at: datetime | None = None,
        cursor_id: UUID | None = None,
        parent_id: UUID | None = None,
    ) -> list[Message]:
        query = (
            select(MessageModel)
            .where(
                MessageModel.workspace_id == workspace_id,
                MessageModel.channel_id == channel_id,
                MessageModel.is_deleted.is_(False),
                MessageModel.parent_id == parent_id,
            )
            .order_by(MessageModel.created_at.desc(), MessageModel.id.desc())
            .limit(limit)
        )

        if cursor_created_at is not None and cursor_id is not None:
            query = query.where(
                or_(
                    MessageModel.created_at < cursor_created_at,
                    and_(
                        MessageModel.created_at == cursor_created_at,
                        MessageModel.id < cursor_id,
                    ),
                )
            )

        result = await session.execute(query)
        return [self._to_entity(model) for model in result.scalars().all()]

    async def count_thread_replies(
        self,
        session: AsyncSession,
        parent_id: UUID,
    ) -> int:
        from sqlalchemy import func

        result = await session.execute(
            select(func.count())
            .select_from(MessageModel)
            .where(
                MessageModel.parent_id == parent_id,
                MessageModel.is_deleted.is_(False),
            )
        )
        return int(result.scalar_one())

    @staticmethod
    def _to_entity(model: MessageModel) -> Message:
        return Message(
            id=model.id,
            channel_id=model.channel_id,
            workspace_id=model.workspace_id,
            author_id=model.author_id,
            content=model.content,
            parent_id=model.parent_id,
            metadata=model.message_metadata,
            is_edited=model.is_edited,
            is_deleted=model.is_deleted,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )
