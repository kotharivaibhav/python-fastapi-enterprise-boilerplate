"""Board API tests."""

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


async def _create_workspace(client: AsyncClient, token: str) -> str:
    response = await client.post(
        "/api/v1/workspaces",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Product Team"},
    )
    return response.json()["id"]


@pytest.mark.asyncio
async def test_create_board_list_and_card(client: AsyncClient) -> None:
    token = await _register_and_login(client, "board-user@collabforge.io", "Board User")
    workspace_id = await _create_workspace(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    board = await client.post(
        f"/api/v1/workspaces/{workspace_id}/boards",
        headers=headers,
        json={"name": "Sprint 12", "description": "Q3 sprint board"},
    )
    assert board.status_code == 201
    board_id = board.json()["id"]

    board_list = await client.post(
        f"/api/v1/workspaces/{workspace_id}/boards/{board_id}/lists",
        headers=headers,
        json={"name": "In Progress"},
    )
    assert board_list.status_code == 201
    list_id = board_list.json()["id"]
    assert board_list.json()["position"] == 1024

    card = await client.post(
        f"/api/v1/workspaces/{workspace_id}/boards/{board_id}/lists/{list_id}/cards",
        headers=headers,
        json={
            "title": "Implement auth",
            "description": "JWT + refresh tokens",
            "labels": ["backend", "priority-high"],
        },
    )
    assert card.status_code == 201
    card_data = card.json()
    assert card_data["title"] == "Implement auth"
    assert card_data["version"] == 1
    assert card_data["labels"] == ["backend", "priority-high"]


@pytest.mark.asyncio
async def test_move_card_with_optimistic_locking(client: AsyncClient) -> None:
    token = await _register_and_login(client, "move-user@collabforge.io", "Move User")
    workspace_id = await _create_workspace(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    board_id = (
        await client.post(
            f"/api/v1/workspaces/{workspace_id}/boards",
            headers=headers,
            json={"name": "Kanban"},
        )
    ).json()["id"]

    todo_id = (
        await client.post(
            f"/api/v1/workspaces/{workspace_id}/boards/{board_id}/lists",
            headers=headers,
            json={"name": "Todo"},
        )
    ).json()["id"]

    done_id = (
        await client.post(
            f"/api/v1/workspaces/{workspace_id}/boards/{board_id}/lists",
            headers=headers,
            json={"name": "Done"},
        )
    ).json()["id"]

    card = await client.post(
        f"/api/v1/workspaces/{workspace_id}/boards/{board_id}/lists/{todo_id}/cards",
        headers=headers,
        json={"title": "Move me"},
    )
    card_id = card.json()["id"]
    version = card.json()["version"]

    moved = await client.patch(
        f"/api/v1/workspaces/{workspace_id}/boards/{board_id}/cards/{card_id}",
        headers=headers,
        json={"version": version, "list_id": done_id, "position": 2048},
    )
    assert moved.status_code == 200
    assert moved.json()["list_id"] == done_id
    assert moved.json()["version"] == 2

    stale = await client.patch(
        f"/api/v1/workspaces/{workspace_id}/boards/{board_id}/cards/{card_id}",
        headers=headers,
        json={"version": version, "title": "Should fail"},
    )
    assert stale.status_code == 409


@pytest.mark.asyncio
async def test_non_member_cannot_access_board(client: AsyncClient) -> None:
    owner_token = await _register_and_login(client, "board-owner@collabforge.io", "Owner")
    outsider_token = await _register_and_login(client, "board-outsider@collabforge.io", "Outsider")

    workspace_id = await _create_workspace(client, owner_token)
    board_id = (
        await client.post(
            f"/api/v1/workspaces/{workspace_id}/boards",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={"name": "Private Board"},
        )
    ).json()["id"]

    denied = await client.get(
        f"/api/v1/workspaces/{workspace_id}/boards/{board_id}",
        headers={"Authorization": f"Bearer {outsider_token}"},
    )
    assert denied.status_code == 403
