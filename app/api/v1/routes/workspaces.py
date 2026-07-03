"""Workspace routes — thin presentation layer with auth required."""

from uuid import UUID

from fastapi import APIRouter, status

from app.api.deps import CurrentUserDep, DbSessionDep, WorkspaceServiceDep
from app.api.v1.schemas.workspace import (
    AddMemberRequest,
    CreateWorkspaceRequest,
    UpdateMemberRoleRequest,
    UpdateWorkspaceRequest,
    WorkspaceMemberResponse,
    WorkspaceResponse,
)
from app.domain.entities.workspace import Workspace
from app.domain.entities.workspace_member import WorkspaceMember

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


def _to_workspace_response(workspace: Workspace) -> WorkspaceResponse:
    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        slug=workspace.slug,
        description=workspace.description,
        owner_id=workspace.owner_id,
        is_active=workspace.is_active,
        created_at=workspace.created_at,
    )


def _to_member_response(member: WorkspaceMember) -> WorkspaceMemberResponse:
    return WorkspaceMemberResponse(
        id=member.id,
        workspace_id=member.workspace_id,
        user_id=member.user_id,
        role=member.role,
        joined_at=member.joined_at,
    )


@router.post(
    "",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a workspace",
)
async def create_workspace(
    body: CreateWorkspaceRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    workspace_service: WorkspaceServiceDep,
) -> WorkspaceResponse:
    workspace = await workspace_service.create_workspace(
        db,
        actor=current_user,
        name=body.name,
        description=body.description,
    )
    return _to_workspace_response(workspace)


@router.get("", response_model=list[WorkspaceResponse], summary="List my workspaces")
async def list_workspaces(
    db: DbSessionDep,
    current_user: CurrentUserDep,
    workspace_service: WorkspaceServiceDep,
) -> list[WorkspaceResponse]:
    workspaces = await workspace_service.list_my_workspaces(db, actor=current_user)
    return [_to_workspace_response(workspace) for workspace in workspaces]


@router.get("/{workspace_id}", response_model=WorkspaceResponse, summary="Get workspace")
async def get_workspace(
    workspace_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    workspace_service: WorkspaceServiceDep,
) -> WorkspaceResponse:
    workspace = await workspace_service.get_workspace(
        db, workspace_id=workspace_id, actor=current_user
    )
    return _to_workspace_response(workspace)


@router.patch("/{workspace_id}", response_model=WorkspaceResponse, summary="Update workspace")
async def update_workspace(
    workspace_id: UUID,
    body: UpdateWorkspaceRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    workspace_service: WorkspaceServiceDep,
) -> WorkspaceResponse:
    workspace = await workspace_service.update_workspace(
        db,
        workspace_id=workspace_id,
        actor=current_user,
        name=body.name,
        description=body.description,
    )
    return _to_workspace_response(workspace)


@router.delete(
    "/{workspace_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete workspace",
)
async def delete_workspace(
    workspace_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    workspace_service: WorkspaceServiceDep,
) -> None:
    await workspace_service.delete_workspace(db, workspace_id=workspace_id, actor=current_user)


@router.get(
    "/{workspace_id}/members",
    response_model=list[WorkspaceMemberResponse],
    summary="List workspace members",
)
async def list_members(
    workspace_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    workspace_service: WorkspaceServiceDep,
) -> list[WorkspaceMemberResponse]:
    members = await workspace_service.list_members(
        db, workspace_id=workspace_id, actor=current_user
    )
    return [_to_member_response(member) for member in members]


@router.post(
    "/{workspace_id}/members",
    response_model=WorkspaceMemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add workspace member",
)
async def add_member(
    workspace_id: UUID,
    body: AddMemberRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    workspace_service: WorkspaceServiceDep,
) -> WorkspaceMemberResponse:
    member = await workspace_service.add_member(
        db,
        workspace_id=workspace_id,
        actor=current_user,
        email=body.email,
        role=body.role,
    )
    return _to_member_response(member)


@router.patch(
    "/{workspace_id}/members/{member_user_id}",
    response_model=WorkspaceMemberResponse,
    summary="Update member role",
)
async def update_member_role(
    workspace_id: UUID,
    member_user_id: UUID,
    body: UpdateMemberRoleRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    workspace_service: WorkspaceServiceDep,
) -> WorkspaceMemberResponse:
    member = await workspace_service.update_member_role(
        db,
        workspace_id=workspace_id,
        actor=current_user,
        member_user_id=member_user_id,
        role=body.role,
    )
    return _to_member_response(member)


@router.delete(
    "/{workspace_id}/members/{member_user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove workspace member",
)
async def remove_member(
    workspace_id: UUID,
    member_user_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    workspace_service: WorkspaceServiceDep,
) -> None:
    await workspace_service.remove_member(
        db,
        workspace_id=workspace_id,
        actor=current_user,
        member_user_id=member_user_id,
    )
