"""Board use cases — Trello-style boards, lists, and cards."""

from datetime import date
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.interfaces.event_publisher import EventPublisherProtocol
from app.domain.entities.board import Board
from app.domain.entities.board_list import BoardList
from app.domain.entities.card import Card
from app.domain.entities.user import User
from app.domain.events.realtime import RealtimeEventBuilder
from app.domain.exceptions import (
    BoardListNotFoundError,
    BoardNotFoundError,
    CardNotFoundError,
    OptimisticLockError,
    WorkspaceAccessDeniedError,
    WorkspaceNotFoundError,
)
from app.infrastructure.database.repositories.board_repository import BoardRepository
from app.infrastructure.database.repositories.workspace_repository import WorkspaceRepository
from app.infrastructure.realtime.noop import NoOpEventPublisher


class BoardService:
    """Workspace-scoped board management with optimistic locking on cards."""

    def __init__(
        self,
        board_repository: BoardRepository | None = None,
        workspace_repository: WorkspaceRepository | None = None,
        event_publisher: EventPublisherProtocol | None = None,
    ) -> None:
        self._boards = board_repository or BoardRepository()
        self._workspaces = workspace_repository or WorkspaceRepository()
        self._events = event_publisher or NoOpEventPublisher()

    async def create_board(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        actor: User,
        name: str,
        description: str | None = None,
    ) -> Board:
        await self._require_workspace_member(session, workspace_id, actor.id)
        return await self._boards.create_board(
            session,
            workspace_id=workspace_id,
            name=name.strip(),
            description=description,
            created_by=actor.id,
        )

    async def list_boards(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        actor: User,
    ) -> list[Board]:
        await self._require_workspace_member(session, workspace_id, actor.id)
        return await self._boards.list_boards(session, workspace_id)

    async def get_board(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        board_id: UUID,
        actor: User,
    ) -> Board:
        await self._require_workspace_member(session, workspace_id, actor.id)
        board = await self._boards.get_board(session, workspace_id, board_id)
        if board is None:
            raise BoardNotFoundError("Board not found")
        return board

    async def delete_board(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        board_id: UUID,
        actor: User,
    ) -> None:
        await self._require_workspace_member(session, workspace_id, actor.id)
        if not await self._boards.deactivate_board(session, workspace_id, board_id):
            raise BoardNotFoundError("Board not found")

    async def create_list(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        board_id: UUID,
        actor: User,
        name: str,
    ) -> BoardList:
        await self._require_board(session, workspace_id, board_id, actor.id)
        return await self._boards.create_list(
            session,
            board_id=board_id,
            workspace_id=workspace_id,
            name=name.strip(),
        )

    async def list_lists(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        board_id: UUID,
        actor: User,
    ) -> list[BoardList]:
        await self._require_board(session, workspace_id, board_id, actor.id)
        return await self._boards.list_lists(session, workspace_id, board_id)

    async def create_card(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        board_id: UUID,
        list_id: UUID,
        actor: User,
        title: str,
        description: str | None = None,
        due_date: date | None = None,
        labels: list[str] | None = None,
        assignee_ids: list[UUID] | None = None,
    ) -> Card:
        await self._require_list(session, workspace_id, board_id, list_id, actor.id)
        return await self._boards.create_card(
            session,
            workspace_id=workspace_id,
            board_id=board_id,
            list_id=list_id,
            title=title.strip(),
            description=description,
            created_by=actor.id,
            due_date=due_date,
            labels=labels,
            assignee_ids=assignee_ids,
        )

    async def list_cards(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        board_id: UUID,
        list_id: UUID,
        actor: User,
    ) -> list[Card]:
        await self._require_list(session, workspace_id, board_id, list_id, actor.id)
        return await self._boards.list_cards_in_list(session, workspace_id, list_id)

    async def update_card(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        board_id: UUID,
        card_id: UUID,
        actor: User,
        expected_version: int,
        list_id: UUID | None = None,
        position: int | None = None,
        title: str | None = None,
        description: str | None = None,
        due_date: date | None = None,
        labels: list[str] | None = None,
        assignee_ids: list[UUID] | None = None,
    ) -> Card:
        await self._require_board(session, workspace_id, board_id, actor.id)

        if list_id is not None:
            await self._require_list(session, workspace_id, board_id, list_id, actor.id)

        existing = await self._boards.get_card(session, workspace_id, card_id)
        if existing is None or existing.board_id != board_id:
            raise CardNotFoundError("Card not found")

        updated = await self._boards.update_card(
            session,
            workspace_id=workspace_id,
            card_id=card_id,
            expected_version=expected_version,
            list_id=list_id,
            position=position,
            title=title.strip() if title else None,
            description=description,
            due_date=due_date,
            labels=labels,
            assignee_ids=assignee_ids,
        )
        if updated is None:
            raise OptimisticLockError(
                "Card was modified by another user. Refresh and try again."
            )

        if list_id is not None or position is not None:
            await self._events.publish(
                RealtimeEventBuilder.card_moved(
                    updated,
                    previous_list_id=existing.list_id,
                    moved_by=actor.id,
                )
            )
        return updated

    async def _require_board(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        board_id: UUID,
        user_id: UUID,
    ) -> Board:
        await self._require_workspace_member(session, workspace_id, user_id)
        board = await self._boards.get_board(session, workspace_id, board_id)
        if board is None:
            raise BoardNotFoundError("Board not found")
        return board

    async def _require_list(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        board_id: UUID,
        list_id: UUID,
        user_id: UUID,
    ) -> BoardList:
        await self._require_board(session, workspace_id, board_id, user_id)
        board_list = await self._boards.get_list(session, workspace_id, board_id, list_id)
        if board_list is None:
            raise BoardListNotFoundError("List not found")
        return board_list

    async def _require_workspace_member(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
    ) -> None:
        workspace = await self._workspaces.get_by_id(session, workspace_id)
        if workspace is None:
            raise WorkspaceNotFoundError("Workspace not found")
        membership = await self._workspaces.get_membership(session, workspace_id, user_id)
        if membership is None:
            raise WorkspaceAccessDeniedError("You do not have access to this workspace")
