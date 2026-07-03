"""Document API schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.domain.enums.block_type import BlockType


class CreateDocumentRequest(BaseModel):
    title: str = Field(min_length=1, max_length=500)


class UpdateDocumentRequest(BaseModel):
    version: int = Field(ge=1, description="Expected version for optimistic locking")
    title: str = Field(min_length=1, max_length=500)


class DocumentResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    title: str
    created_by: UUID
    version: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CreateBlockRequest(BaseModel):
    block_type: BlockType
    content: dict[str, Any] = Field(default_factory=dict)
    parent_id: UUID | None = None


class UpdateBlockRequest(BaseModel):
    version: int = Field(ge=1, description="Expected version for optimistic locking")
    block_type: BlockType | None = None
    content: dict[str, Any] | None = None
    position: int | None = Field(default=None, ge=0)
    parent_id: UUID | None = None


class BlockResponse(BaseModel):
    id: UUID
    document_id: UUID
    workspace_id: UUID
    parent_id: UUID | None
    block_type: BlockType
    content: dict[str, Any]
    position: int
    created_by: UUID
    version: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class DocumentDetailResponse(BaseModel):
    document: DocumentResponse
    blocks: list[BlockResponse]
