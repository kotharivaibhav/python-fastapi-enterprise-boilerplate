"""Workspace API tests."""

import pytest
from httpx import AsyncClient


async def _register_and_login(client: AsyncClient, email: str, name: str) -> str:
    await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "securepass123", "full_name": name},
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "securepass123"},
    )
    return login.json()["access_token"]


@pytest.mark.asyncio
async def test_create_list_and_get_workspace(client: AsyncClient) -> None:
    token = await _register_and_login(client, "owner@collabforge.io", "Owner")

    create_response = await client.post(
        "/api/v1/workspaces",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Engineering Team", "description": "Core product engineering"},
    )
    assert create_response.status_code == 201
    workspace = create_response.json()
    assert workspace["name"] == "Engineering Team"
    assert workspace["slug"] == "engineering-team"
    workspace_id = workspace["id"]

    list_response = await client.get(
        "/api/v1/workspaces",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1

    get_response = await client.get(
        f"/api/v1/workspaces/{workspace_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert get_response.status_code == 200
    assert get_response.json()["id"] == workspace_id


@pytest.mark.asyncio
async def test_non_member_cannot_access_workspace(client: AsyncClient) -> None:
    owner_token = await _register_and_login(client, "ws-owner@collabforge.io", "Owner")
    outsider_token = await _register_and_login(client, "outsider@collabforge.io", "Outsider")

    create_response = await client.post(
        "/api/v1/workspaces",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"name": "Private Team"},
    )
    workspace_id = create_response.json()["id"]

    denied_response = await client.get(
        f"/api/v1/workspaces/{workspace_id}",
        headers={"Authorization": f"Bearer {outsider_token}"},
    )
    assert denied_response.status_code == 403


@pytest.mark.asyncio
async def test_admin_can_add_and_remove_member(client: AsyncClient) -> None:
    admin_token = await _register_and_login(client, "admin@collabforge.io", "Admin")
    await _register_and_login(client, "member@collabforge.io", "Member")

    workspace = await client.post(
        "/api/v1/workspaces",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "Growth Team"},
    )
    workspace_id = workspace.json()["id"]

    add_response = await client.post(
        f"/api/v1/workspaces/{workspace_id}/members",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"email": "member@collabforge.io", "role": "member"},
    )
    assert add_response.status_code == 201
    member_user_id = add_response.json()["user_id"]

    members_response = await client.get(
        f"/api/v1/workspaces/{workspace_id}/members",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert members_response.status_code == 200
    assert len(members_response.json()) == 2

    remove_response = await client.delete(
        f"/api/v1/workspaces/{workspace_id}/members/{member_user_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert remove_response.status_code == 204


@pytest.mark.asyncio
async def test_member_cannot_add_other_members(client: AsyncClient) -> None:
    admin_token = await _register_and_login(client, "team-admin@collabforge.io", "Team Admin")
    await _register_and_login(client, "plain-member@collabforge.io", "Plain Member")
    await _register_and_login(client, "new-user@collabforge.io", "New User")

    workspace = await client.post(
        "/api/v1/workspaces",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "Support Team"},
    )
    workspace_id = workspace.json()["id"]

    add_member = await client.post(
        f"/api/v1/workspaces/{workspace_id}/members",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"email": "plain-member@collabforge.io", "role": "member"},
    )
    assert add_member.status_code == 201

    member_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "plain-member@collabforge.io", "password": "securepass123"},
    )
    member_token = member_login.json()["access_token"]

    forbidden = await client.post(
        f"/api/v1/workspaces/{workspace_id}/members",
        headers={"Authorization": f"Bearer {member_token}"},
        json={"email": "new-user@collabforge.io", "role": "member"},
    )
    assert forbidden.status_code == 403


@pytest.mark.asyncio
async def test_unauthenticated_workspace_request_returns_401(client: AsyncClient) -> None:
    response = await client.get("/api/v1/workspaces")
    assert response.status_code == 401
