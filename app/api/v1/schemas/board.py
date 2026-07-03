"""Board API schemas."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class CreateBoardRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)


class BoardResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    name: str
    description: str | None
    created_by: UUID
    is_active: bool
    created_at: datetime


class CreateBoardListRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class BoardListResponse(BaseModel):
    id: UUID
    board_id: UUID
    workspace_id: UUID
    name: str
    position: int
    is_active: bool
    created_at: datetime


class CreateCardRequest(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=5000)
    due_date: date | None = None
    labels: list[str] = Field(default_factory=list)
    assignee_ids: list[UUID] = Field(default_factory=list)


class UpdateCardRequest(BaseModel):
    version: int = Field(ge=1, description="Expected version for optimistic locking")
    list_id: UUID | None = None
    position: int | None = Field(default=None, ge=0)
    title: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=5000)
    due_date: date | None = None
    labels: list[str] | None = None
    assignee_ids: list[UUID] | None = None


class CardResponse(BaseModel):
    id: UUID
    board_id: UUID
    list_id: UUID
    workspace_id: UUID
    title: str
    description: str | None
    position: int
    due_date: date | None
    labels: list[str]
    assignee_ids: list[UUID]
    created_by: UUID
    version: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
