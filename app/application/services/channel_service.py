"""
Channel and messaging use cases — workspace-scoped with access control.

Tenant isolation chain:
  workspace membership → channel access → message operations
"""

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.interfaces.event_publisher import EventPublisherProtocol
from app.application.interfaces.task_dispatcher import TaskDispatcherProtocol
from app.core.pagination import PageCursor, decode_cursor, encode_cursor
from app.domain.entities.channel import Channel
from app.domain.entities.message import Message
from app.domain.entities.user import User
from app.domain.enums.channel_type import ChannelType
from app.domain.enums.role import Role
from app.domain.events.realtime import RealtimeEventBuilder
from app.domain.exceptions import (
    ChannelAccessDeniedError,
    ChannelAlreadyExistsError,
    ChannelNotFoundError,
    InsufficientPermissionError,
    MessageNotFoundError,
    WorkspaceAccessDeniedError,
    WorkspaceNotFoundError,
)
from app.infrastructure.database.repositories.channel_repository import ChannelRepository
from app.infrastructure.database.repositories.message_repository import MessageRepository
from app.infrastructure.database.repositories.workspace_repository import WorkspaceRepository
from app.infrastructure.realtime.noop import NoOpEventPublisher
from app.infrastructure.tasks.noop import NoOpTaskDispatcher

_ADMIN_ROLES = {Role.ADMIN}
_DEFAULT_PAGE_SIZE = 50
_MAX_PAGE_SIZE = 100


class ChannelService:
    """Channel CRUD and access control within a workspace."""

    def __init__(
        self,
        channel_repository: ChannelRepository | None = None,
        workspace_repository: WorkspaceRepository | None = None,
    ) -> None:
        self._channels = channel_repository or ChannelRepository()
        self._workspaces = workspace_repository or WorkspaceRepository()

    async def create_channel(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        actor: User,
        name: str,
        description: str | None = None,
        channel_type: ChannelType = ChannelType.PUBLIC,
    ) -> Channel:
        await self._require_workspace_member(session, workspace_id, actor.id)

        normalized_name = name.lower().strip()
        if await self._channels.name_exists(session, workspace_id, normalized_name):
            raise ChannelAlreadyExistsError("A channel with this name already exists")

        channel = await self._channels.create(
            session,
            workspace_id=workspace_id,
            name=normalized_name,
            description=description,
            channel_type=channel_type,
            created_by=actor.id,
        )

        if channel_type == ChannelType.PRIVATE:
            await self._channels.add_member(session, channel_id=channel.id, user_id=actor.id)

        return channel

    async def list_channels(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        actor: User,
    ) -> list[Channel]:
        await self._require_workspace_member(session, workspace_id, actor.id)
        channels = await self._channels.list_for_workspace(session, workspace_id)

        visible: list[Channel] = []
        for channel in channels:
            if await self._can_access_channel(session, channel, actor.id):
                visible.append(channel)
        return visible

    async def get_channel(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        channel_id: UUID,
        actor: User,
    ) -> Channel:
        channel = await self._get_channel_or_404(session, workspace_id, channel_id)
        await self._require_channel_access(session, channel, actor.id)
        return channel

    async def delete_channel(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        channel_id: UUID,
        actor: User,
    ) -> None:
        channel = await self._get_channel_or_404(session, workspace_id, channel_id)
        membership = await self._require_workspace_member(session, workspace_id, actor.id)

        if actor.id != channel.created_by and membership.role not in _ADMIN_ROLES:
            raise InsufficientPermissionError("Only the creator or a workspace admin can delete")

        await self._channels.deactivate(session, workspace_id, channel_id)

    async def _get_channel_or_404(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        channel_id: UUID,
    ) -> Channel:
        channel = await self._channels.get_by_id(session, workspace_id, channel_id)
        if channel is None:
            raise ChannelNotFoundError("Channel not found")
        return channel

    async def _require_workspace_member(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
    ):
        workspace = await self._workspaces.get_by_id(session, workspace_id)
        if workspace is None:
            raise WorkspaceNotFoundError("Workspace not found")
        membership = await self._workspaces.get_membership(session, workspace_id, user_id)
        if membership is None:
            raise WorkspaceAccessDeniedError("You do not have access to this workspace")
        return membership

    async def _can_access_channel(
        self,
        session: AsyncSession,
        channel: Channel,
        user_id: UUID,
    ) -> bool:
        if channel.channel_type == ChannelType.PUBLIC:
            return True
        return await self._channels.is_member(session, channel.id, user_id)

    async def _require_channel_access(
        self,
        session: AsyncSession,
        channel: Channel,
        user_id: UUID,
    ) -> None:
        if not await self._can_access_channel(session, channel, user_id):
            raise ChannelAccessDeniedError("You do not have access to this channel")


class MessageService:
    """Message posting and cursor-paginated history."""

    def __init__(
        self,
        message_repository: MessageRepository | None = None,
        channel_service: ChannelService | None = None,
        event_publisher: EventPublisherProtocol | None = None,
        task_dispatcher: TaskDispatcherProtocol | None = None,
    ) -> None:
        self._messages = message_repository or MessageRepository()
        self._channels = channel_service or ChannelService()
        self._events = event_publisher or NoOpEventPublisher()
        self._tasks = task_dispatcher or NoOpTaskDispatcher()

    async def post_message(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        channel_id: UUID,
        actor: User,
        content: str,
        parent_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Message:
        channel = await self._channels.get_channel(
            session, workspace_id=workspace_id, channel_id=channel_id, actor=actor
        )

        if parent_id is not None:
            parent = await self._messages.get_by_id(
                session, workspace_id, channel_id, parent_id
            )
            if parent is None:
                raise MessageNotFoundError("Parent message not found")
            if parent.parent_id is not None:
                raise MessageNotFoundError("Cannot reply to a thread reply — use thread root")

        message = await self._messages.create(
            session,
            workspace_id=workspace_id,
            channel_id=channel.id,
            author_id=actor.id,
            content=content.strip(),
            parent_id=parent_id,
            metadata=metadata,
        )
        await self._events.publish(RealtimeEventBuilder.message_created(message))
        self._enqueue_mention_notifications(message, actor)
        return message

    def _enqueue_mention_notifications(self, message: Message, actor: User) -> None:
        mentions = message.metadata.get("mentions", [])
        if not isinstance(mentions, list):
            return
        for mention in mentions:
            if not isinstance(mention, str) or not mention.strip():
                continue
            recipient_email = mention.strip().lower()
            if recipient_email == actor.email.lower():
                continue
            self._tasks.enqueue_mention_notification(
                recipient_email=recipient_email,
                message_id=message.id,
                channel_id=message.channel_id,
                workspace_id=message.workspace_id,
                author_name=actor.full_name,
                content_preview=message.content,
            )

    async def list_messages(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        channel_id: UUID,
        actor: User,
        limit: int = _DEFAULT_PAGE_SIZE,
        cursor: str | None = None,
        parent_id: UUID | None = None,
    ) -> tuple[list[Message], str | None]:
        await self._channels.get_channel(
            session, workspace_id=workspace_id, channel_id=channel_id, actor=actor
        )

        effective_limit = min(max(limit, 1), _MAX_PAGE_SIZE)
        page_cursor: PageCursor | None = None
        if cursor:
            try:
                page_cursor = decode_cursor(cursor)
            except ValueError as exc:
                raise MessageNotFoundError("Invalid pagination cursor") from exc

        messages = await self._messages.list_channel_messages(
            session,
            workspace_id=workspace_id,
            channel_id=channel_id,
            limit=effective_limit + 1,
            cursor_created_at=page_cursor.created_at if page_cursor else None,
            cursor_id=page_cursor.message_id if page_cursor else None,
            parent_id=parent_id,
        )

        has_more = len(messages) > effective_limit
        page = messages[:effective_limit]
        next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if has_more and page else None
        return page, next_cursor
