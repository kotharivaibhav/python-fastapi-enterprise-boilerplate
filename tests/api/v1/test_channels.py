"""Channel and messaging API tests."""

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


async def _create_workspace(client: AsyncClient, token: str, name: str = "Engineering") -> str:
    response = await client.post(
        "/api/v1/workspaces",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": name},
    )
    return response.json()["id"]


@pytest.mark.asyncio
async def test_create_channel_and_post_message(client: AsyncClient) -> None:
    token = await _register_and_login(client, "ch-user@collabforge.io", "Channel User")
    workspace_id = await _create_workspace(client, token)

    channel_response = await client.post(
        f"/api/v1/workspaces/{workspace_id}/channels",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "general", "description": "General discussion"},
    )
    assert channel_response.status_code == 201
    channel = channel_response.json()
    assert channel["name"] == "general"
    channel_id = channel["id"]

    message_response = await client.post(
        f"/api/v1/workspaces/{workspace_id}/channels/{channel_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "content": "Hello team!",
            "metadata": {"mentions": [], "priority": "normal"},
        },
    )
    assert message_response.status_code == 201
    message = message_response.json()
    assert message["content"] == "Hello team!"
    assert message["metadata"]["priority"] == "normal"


@pytest.mark.asyncio
async def test_list_messages_with_cursor_pagination(client: AsyncClient) -> None:
    token = await _register_and_login(client, "paginate@collabforge.io", "Paginate User")
    workspace_id = await _create_workspace(client, token)

    channel = await client.post(
        f"/api/v1/workspaces/{workspace_id}/channels",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "random"},
    )
    channel_id = channel.json()["id"]

    for index in range(3):
        await client.post(
            f"/api/v1/workspaces/{workspace_id}/channels/{channel_id}/messages",
            headers={"Authorization": f"Bearer {token}"},
            json={"content": f"Message {index}"},
        )

    first_page = await client.get(
        f"/api/v1/workspaces/{workspace_id}/channels/{channel_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
        params={"limit": 2},
    )
    assert first_page.status_code == 200
    page_data = first_page.json()
    assert len(page_data["items"]) == 2
    assert page_data["has_more"] is True
    assert page_data["next_cursor"] is not None

    second_page = await client.get(
        f"/api/v1/workspaces/{workspace_id}/channels/{channel_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
        params={"limit": 2, "cursor": page_data["next_cursor"]},
    )
    assert second_page.status_code == 200
    assert len(second_page.json()["items"]) >= 1


@pytest.mark.asyncio
async def test_thread_reply(client: AsyncClient) -> None:
    token = await _register_and_login(client, "thread@collabforge.io", "Thread User")
    workspace_id = await _create_workspace(client, token)

    channel = await client.post(
        f"/api/v1/workspaces/{workspace_id}/channels",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "dev"},
    )
    channel_id = channel.json()["id"]

    parent = await client.post(
        f"/api/v1/workspaces/{workspace_id}/channels/{channel_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
        json={"content": "Parent message"},
    )
    parent_id = parent.json()["id"]

    reply = await client.post(
        f"/api/v1/workspaces/{workspace_id}/channels/{channel_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
        json={"content": "Thread reply", "parent_id": parent_id},
    )
    assert reply.status_code == 201
    assert reply.json()["parent_id"] == parent_id

    thread_messages = await client.get(
        f"/api/v1/workspaces/{workspace_id}/channels/{channel_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
        params={"parent_id": parent_id},
    )
    assert thread_messages.status_code == 200
    assert len(thread_messages.json()["items"]) == 1


@pytest.mark.asyncio
async def test_private_channel_access_denied_for_non_member(client: AsyncClient) -> None:
    owner_token = await _register_and_login(client, "private-owner@collabforge.io", "Owner")
    outsider_token = await _register_and_login(client, "private-outsider@collabforge.io", "Outsider")

    workspace_id = await _create_workspace(client, owner_token)
    await client.post(
        f"/api/v1/workspaces/{workspace_id}/members",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"email": "private-outsider@collabforge.io", "role": "member"},
    )

    channel = await client.post(
        f"/api/v1/workspaces/{workspace_id}/channels",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"name": "secret", "channel_type": "private"},
    )
    channel_id = channel.json()["id"]

    denied = await client.get(
        f"/api/v1/workspaces/{workspace_id}/channels/{channel_id}",
        headers={"Authorization": f"Bearer {outsider_token}"},
    )
    assert denied.status_code == 403
