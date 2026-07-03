"""Board repository — boards, lists, and cards."""

from datetime import date
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.entities.board import Board
from app.domain.entities.board_list import BoardList
from app.domain.entities.card import Card
from app.infrastructure.database.models.board import BoardListModel, BoardModel
from app.infrastructure.database.models.card import CardAssigneeModel, CardModel

POSITION_GAP = 1024


class BoardRepository:
    async def create_board(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        name: str,
        description: str | None,
        created_by: UUID,
    ) -> Board:
        model = BoardModel(
            workspace_id=workspace_id,
            name=name,
            description=description,
            created_by=created_by,
        )
        session.add(model)
        await session.flush()
        await session.refresh(model)
        return self._to_board(model)

    async def get_board(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        board_id: UUID,
    ) -> Board | None:
        result = await session.execute(
            select(BoardModel).where(
                BoardModel.id == board_id,
                BoardModel.workspace_id == workspace_id,
                BoardModel.is_active.is_(True),
            )
        )
        model = result.scalar_one_or_none()
        return self._to_board(model) if model else None

    async def list_boards(self, session: AsyncSession, workspace_id: UUID) -> list[Board]:
        result = await session.execute(
            select(BoardModel)
            .where(BoardModel.workspace_id == workspace_id, BoardModel.is_active.is_(True))
            .order_by(BoardModel.created_at.asc())
        )
        return [self._to_board(model) for model in result.scalars().all()]

    async def deactivate_board(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        board_id: UUID,
    ) -> bool:
        result = await session.execute(
            update(BoardModel)
            .where(
                BoardModel.id == board_id,
                BoardModel.workspace_id == workspace_id,
                BoardModel.is_active.is_(True),
            )
            .values(is_active=False)
        )
        return result.rowcount > 0

    async def create_list(
        self,
        session: AsyncSession,
        *,
        board_id: UUID,
        workspace_id: UUID,
        name: str,
    ) -> BoardList:
        position = await self._next_list_position(session, board_id)
        model = BoardListModel(
            board_id=board_id,
            workspace_id=workspace_id,
            name=name,
            position=position,
        )
        session.add(model)
        await session.flush()
        await session.refresh(model)
        return self._to_list(model)

    async def get_list(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        board_id: UUID,
        list_id: UUID,
    ) -> BoardList | None:
        result = await session.execute(
            select(BoardListModel).where(
                BoardListModel.id == list_id,
                BoardListModel.board_id == board_id,
                BoardListModel.workspace_id == workspace_id,
                BoardListModel.is_active.is_(True),
            )
        )
        model = result.scalar_one_or_none()
        return self._to_list(model) if model else None

    async def list_lists(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        board_id: UUID,
    ) -> list[BoardList]:
        result = await session.execute(
            select(BoardListModel)
            .where(
                BoardListModel.board_id == board_id,
                BoardListModel.workspace_id == workspace_id,
                BoardListModel.is_active.is_(True),
            )
            .order_by(BoardListModel.position.asc())
        )
        return [self._to_list(model) for model in result.scalars().all()]

    async def create_card(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        board_id: UUID,
        list_id: UUID,
        title: str,
        description: str | None,
        created_by: UUID,
        due_date: date | None = None,
        labels: list[str] | None = None,
        assignee_ids: list[UUID] | None = None,
    ) -> Card:
        position = await self._next_card_position(session, list_id)
        model = CardModel(
            workspace_id=workspace_id,
            board_id=board_id,
            list_id=list_id,
            title=title,
            description=description,
            position=position,
            due_date=due_date,
            labels=labels or [],
            created_by=created_by,
        )
        session.add(model)
        await session.flush()

        if assignee_ids:
            for user_id in assignee_ids:
                session.add(CardAssigneeModel(card_id=model.id, user_id=user_id))
            await session.flush()

        return await self._load_card(session, model.id, workspace_id)

    async def get_card(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        card_id: UUID,
    ) -> Card | None:
        return await self._load_card(session, card_id, workspace_id)

    async def list_cards_in_list(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        list_id: UUID,
    ) -> list[Card]:
        result = await session.execute(
            select(CardModel)
            .options(selectinload(CardModel.assignees))
            .where(
                CardModel.list_id == list_id,
                CardModel.workspace_id == workspace_id,
                CardModel.is_active.is_(True),
            )
            .order_by(CardModel.position.asc())
        )
        return [self._to_card(model) for model in result.scalars().unique().all()]

    async def update_card(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        card_id: UUID,
        expected_version: int,
        list_id: UUID | None = None,
        position: int | None = None,
        title: str | None = None,
        description: str | None = None,
        due_date: date | None = None,
        labels: list[str] | None = None,
        assignee_ids: list[UUID] | None = None,
    ) -> Card | None:
        values: dict[str, object] = {"version": expected_version + 1}
        if list_id is not None:
            values["list_id"] = list_id
        if position is not None:
            values["position"] = position
        if title is not None:
            values["title"] = title
        if description is not None:
            values["description"] = description
        if due_date is not None:
            values["due_date"] = due_date
        if labels is not None:
            values["labels"] = labels

        result = await session.execute(
            update(CardModel)
            .where(
                CardModel.id == card_id,
                CardModel.workspace_id == workspace_id,
                CardModel.version == expected_version,
                CardModel.is_active.is_(True),
            )
            .values(**values)
        )
        if result.rowcount == 0:
            return None

        if assignee_ids is not None:
            existing = await session.execute(
                select(CardAssigneeModel).where(CardAssigneeModel.card_id == card_id)
            )
            for row in existing.scalars().all():
                await session.delete(row)
            for user_id in assignee_ids:
                session.add(CardAssigneeModel(card_id=card_id, user_id=user_id))
            await session.flush()

        return await self._load_card(session, card_id, workspace_id)

    async def _load_card(
        self,
        session: AsyncSession,
        card_id: UUID,
        workspace_id: UUID,
    ) -> Card | None:
        result = await session.execute(
            select(CardModel)
            .options(selectinload(CardModel.assignees))
            .where(
                CardModel.id == card_id,
                CardModel.workspace_id == workspace_id,
                CardModel.is_active.is_(True),
            )
        )
        model = result.scalar_one_or_none()
        return self._to_card(model) if model else None

    async def _next_list_position(self, session: AsyncSession, board_id: UUID) -> int:
        result = await session.execute(
            select(func.coalesce(func.max(BoardListModel.position), 0)).where(
                BoardListModel.board_id == board_id,
                BoardListModel.is_active.is_(True),
            )
        )
        return int(result.scalar_one()) + POSITION_GAP

    async def _next_card_position(self, session: AsyncSession, list_id: UUID) -> int:
        result = await session.execute(
            select(func.coalesce(func.max(CardModel.position), 0)).where(
                CardModel.list_id == list_id,
                CardModel.is_active.is_(True),
            )
        )
        return int(result.scalar_one()) + POSITION_GAP

    @staticmethod
    def _to_board(model: BoardModel) -> Board:
        return Board(
            id=model.id,
            workspace_id=model.workspace_id,
            name=model.name,
            description=model.description,
            created_by=model.created_by,
            is_active=model.is_active,
            created_at=model.created_at,
        )

    @staticmethod
    def _to_list(model: BoardListModel) -> BoardList:
        return BoardList(
            id=model.id,
            board_id=model.board_id,
            workspace_id=model.workspace_id,
            name=model.name,
            position=model.position,
            is_active=model.is_active,
            created_at=model.created_at,
        )

    @staticmethod
    def _to_card(model: CardModel) -> Card:
        return Card(
            id=model.id,
            board_id=model.board_id,
            list_id=model.list_id,
            workspace_id=model.workspace_id,
            title=model.title,
            description=model.description,
            position=model.position,
            due_date=model.due_date,
            labels=tuple(model.labels),
            assignee_ids=tuple(assignee.user_id for assignee in model.assignees),
            created_by=model.created_by,
            version=model.version,
            is_active=model.is_active,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )
