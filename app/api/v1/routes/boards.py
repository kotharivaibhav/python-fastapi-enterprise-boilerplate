"""Board routes — Trello-style boards nested under workspaces."""

from uuid import UUID

from fastapi import APIRouter, status

from app.api.deps import BoardServiceDep, CurrentUserDep, DbSessionDep
from app.api.v1.schemas.board import (
    BoardListResponse,
    BoardResponse,
    CardResponse,
    CreateBoardListRequest,
    CreateBoardRequest,
    CreateCardRequest,
    UpdateCardRequest,
)
from app.domain.entities.board import Board
from app.domain.entities.board_list import BoardList
from app.domain.entities.card import Card

router = APIRouter(prefix="/workspaces/{workspace_id}/boards", tags=["Boards"])


def _to_board(board: Board) -> BoardResponse:
    return BoardResponse(
        id=board.id,
        workspace_id=board.workspace_id,
        name=board.name,
        description=board.description,
        created_by=board.created_by,
        is_active=board.is_active,
        created_at=board.created_at,
    )


def _to_list(board_list: BoardList) -> BoardListResponse:
    return BoardListResponse(
        id=board_list.id,
        board_id=board_list.board_id,
        workspace_id=board_list.workspace_id,
        name=board_list.name,
        position=board_list.position,
        is_active=board_list.is_active,
        created_at=board_list.created_at,
    )


def _to_card(card: Card) -> CardResponse:
    return CardResponse(
        id=card.id,
        board_id=card.board_id,
        list_id=card.list_id,
        workspace_id=card.workspace_id,
        title=card.title,
        description=card.description,
        position=card.position,
        due_date=card.due_date,
        labels=list(card.labels),
        assignee_ids=list(card.assignee_ids),
        created_by=card.created_by,
        version=card.version,
        is_active=card.is_active,
        created_at=card.created_at,
        updated_at=card.updated_at,
    )


@router.post("", response_model=BoardResponse, status_code=status.HTTP_201_CREATED)
async def create_board(
    workspace_id: UUID,
    body: CreateBoardRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    board_service: BoardServiceDep,
) -> BoardResponse:
    board = await board_service.create_board(
        db,
        workspace_id=workspace_id,
        actor=current_user,
        name=body.name,
        description=body.description,
    )
    return _to_board(board)


@router.get("", response_model=list[BoardResponse])
async def list_boards(
    workspace_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    board_service: BoardServiceDep,
) -> list[BoardResponse]:
    boards = await board_service.list_boards(db, workspace_id=workspace_id, actor=current_user)
    return [_to_board(board) for board in boards]


@router.get("/{board_id}", response_model=BoardResponse)
async def get_board(
    workspace_id: UUID,
    board_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    board_service: BoardServiceDep,
) -> BoardResponse:
    board = await board_service.get_board(
        db, workspace_id=workspace_id, board_id=board_id, actor=current_user
    )
    return _to_board(board)


@router.delete("/{board_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_board(
    workspace_id: UUID,
    board_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    board_service: BoardServiceDep,
) -> None:
    await board_service.delete_board(
        db, workspace_id=workspace_id, board_id=board_id, actor=current_user
    )


@router.post(
    "/{board_id}/lists",
    response_model=BoardListResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_list(
    workspace_id: UUID,
    board_id: UUID,
    body: CreateBoardListRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    board_service: BoardServiceDep,
) -> BoardListResponse:
    board_list = await board_service.create_list(
        db,
        workspace_id=workspace_id,
        board_id=board_id,
        actor=current_user,
        name=body.name,
    )
    return _to_list(board_list)


@router.get("/{board_id}/lists", response_model=list[BoardListResponse])
async def list_lists(
    workspace_id: UUID,
    board_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    board_service: BoardServiceDep,
) -> list[BoardListResponse]:
    lists = await board_service.list_lists(
        db, workspace_id=workspace_id, board_id=board_id, actor=current_user
    )
    return [_to_list(board_list) for board_list in lists]


@router.post(
    "/{board_id}/lists/{list_id}/cards",
    response_model=CardResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_card(
    workspace_id: UUID,
    board_id: UUID,
    list_id: UUID,
    body: CreateCardRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    board_service: BoardServiceDep,
) -> CardResponse:
    card = await board_service.create_card(
        db,
        workspace_id=workspace_id,
        board_id=board_id,
        list_id=list_id,
        actor=current_user,
        title=body.title,
        description=body.description,
        due_date=body.due_date,
        labels=body.labels,
        assignee_ids=body.assignee_ids,
    )
    return _to_card(card)


@router.get("/{board_id}/lists/{list_id}/cards", response_model=list[CardResponse])
async def list_cards(
    workspace_id: UUID,
    board_id: UUID,
    list_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    board_service: BoardServiceDep,
) -> list[CardResponse]:
    cards = await board_service.list_cards(
        db,
        workspace_id=workspace_id,
        board_id=board_id,
        list_id=list_id,
        actor=current_user,
    )
    return [_to_card(card) for card in cards]


@router.patch("/{board_id}/cards/{card_id}", response_model=CardResponse)
async def update_card(
    workspace_id: UUID,
    board_id: UUID,
    card_id: UUID,
    body: UpdateCardRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    board_service: BoardServiceDep,
) -> CardResponse:
    card = await board_service.update_card(
        db,
        workspace_id=workspace_id,
        board_id=board_id,
        card_id=card_id,
        actor=current_user,
        expected_version=body.version,
        list_id=body.list_id,
        position=body.position,
        title=body.title,
        description=body.description,
        due_date=body.due_date,
        labels=body.labels,
        assignee_ids=body.assignee_ids,
    )
    return _to_card(card)
