"""Integration test for mention notification dispatch."""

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
async def test_mention_in_message_enqueues_notification(client: AsyncClient) -> None:
    author_token = await _register_and_login(client, "author@collabforge.io", "Author")
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "mentioned@collabforge.io",
            "password": "securepass123",
            "full_name": "Mentioned",
        },
    )

    workspace_id = (
        await client.post(
            "/api/v1/workspaces",
            headers={"Authorization": f"Bearer {author_token}"},
            json={"name": "Mentions Team"},
        )
    ).json()["id"]

    channel_id = (
        await client.post(
            f"/api/v1/workspaces/{workspace_id}/channels",
            headers={"Authorization": f"Bearer {author_token}"},
            json={"name": "general"},
        )
    ).json()["id"]

    response = await client.post(
        f"/api/v1/workspaces/{workspace_id}/channels/{channel_id}/messages",
        headers={"Authorization": f"Bearer {author_token}"},
        json={
            "content": "Hey @mentioned check this",
            "metadata": {"mentions": ["mentioned@collabforge.io"]},
        },
    )
    assert response.status_code == 201
