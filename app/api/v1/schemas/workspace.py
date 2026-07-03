"""Workspace API schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.domain.enums.role import Role


class CreateWorkspaceRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)


class UpdateWorkspaceRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)


class WorkspaceResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str | None
    owner_id: UUID
    is_active: bool
    created_at: datetime


class WorkspaceMemberResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    user_id: UUID
    role: Role
    joined_at: datetime


class AddMemberRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    role: Role = Role.MEMBER


class UpdateMemberRoleRequest(BaseModel):
    role: Role
