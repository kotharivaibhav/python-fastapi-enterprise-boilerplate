"""Channel and message routes — nested under workspaces."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.deps import ChannelServiceDep, CurrentUserDep, DbSessionDep, MessageServiceDep
from app.api.v1.schemas.channel import (
    ChannelResponse,
    CreateChannelRequest,
    CreateMessageRequest,
    MessageListResponse,
    MessageResponse,
)
from app.domain.entities.channel import Channel
from app.domain.entities.message import Message

router = APIRouter(prefix="/workspaces/{workspace_id}/channels", tags=["Channels"])


def _to_channel(channel: Channel) -> ChannelResponse:
    return ChannelResponse(
        id=channel.id,
        workspace_id=channel.workspace_id,
        name=channel.name,
        description=channel.description,
        channel_type=channel.channel_type,
        created_by=channel.created_by,
        is_active=channel.is_active,
        created_at=channel.created_at,
    )


def _to_message(message: Message) -> MessageResponse:
    return MessageResponse(
        id=message.id,
        channel_id=message.channel_id,
        workspace_id=message.workspace_id,
        author_id=message.author_id,
        content=message.content,
        parent_id=message.parent_id,
        metadata=message.metadata,
        is_edited=message.is_edited,
        is_deleted=message.is_deleted,
        created_at=message.created_at,
        updated_at=message.updated_at,
    )


@router.post(
    "",
    response_model=ChannelResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a channel",
)
async def create_channel(
    workspace_id: UUID,
    body: CreateChannelRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    channel_service: ChannelServiceDep,
) -> ChannelResponse:
    channel = await channel_service.create_channel(
        db,
        workspace_id=workspace_id,
        actor=current_user,
        name=body.name,
        description=body.description,
        channel_type=body.channel_type,
    )
    return _to_channel(channel)


@router.get("", response_model=list[ChannelResponse], summary="List accessible channels")
async def list_channels(
    workspace_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    channel_service: ChannelServiceDep,
) -> list[ChannelResponse]:
    channels = await channel_service.list_channels(
        db, workspace_id=workspace_id, actor=current_user
    )
    return [_to_channel(channel) for channel in channels]


@router.get("/{channel_id}", response_model=ChannelResponse, summary="Get channel")
async def get_channel(
    workspace_id: UUID,
    channel_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    channel_service: ChannelServiceDep,
) -> ChannelResponse:
    channel = await channel_service.get_channel(
        db, workspace_id=workspace_id, channel_id=channel_id, actor=current_user
    )
    return _to_channel(channel)


@router.delete(
    "/{channel_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete channel",
)
async def delete_channel(
    workspace_id: UUID,
    channel_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    channel_service: ChannelServiceDep,
) -> None:
    await channel_service.delete_channel(
        db, workspace_id=workspace_id, channel_id=channel_id, actor=current_user
    )


@router.post(
    "/{channel_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Post a message",
)
async def post_message(
    workspace_id: UUID,
    channel_id: UUID,
    body: CreateMessageRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    message_service: MessageServiceDep,
) -> MessageResponse:
    message = await message_service.post_message(
        db,
        workspace_id=workspace_id,
        channel_id=channel_id,
        actor=current_user,
        content=body.content,
        parent_id=body.parent_id,
        metadata=body.metadata,
    )
    return _to_message(message)


@router.get(
    "/{channel_id}/messages",
    response_model=MessageListResponse,
    summary="List channel messages (cursor pagination)",
)
async def list_messages(
    workspace_id: UUID,
    channel_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    message_service: MessageServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
    parent_id: Annotated[UUID | None, Query()] = None,
) -> MessageListResponse:
    messages, next_cursor = await message_service.list_messages(
        db,
        workspace_id=workspace_id,
        channel_id=channel_id,
        actor=current_user,
        limit=limit,
        cursor=cursor,
        parent_id=parent_id,
    )
    return MessageListResponse(
        items=[_to_message(message) for message in messages],
        next_cursor=next_cursor,
        has_more=next_cursor is not None,
    )
