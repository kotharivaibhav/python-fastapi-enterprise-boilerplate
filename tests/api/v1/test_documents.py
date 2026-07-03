"""Document API tests."""

import json
import time

import pytest
from httpx import AsyncClient
from starlette.testclient import TestClient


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
        json={"name": "Docs Team"},
    )
    return response.json()["id"]


@pytest.mark.asyncio
async def test_create_document_with_blocks(client: AsyncClient) -> None:
    token = await _register_and_login(client, "doc-user@collabforge.io", "Doc User")
    workspace_id = await _create_workspace(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    doc = await client.post(
        f"/api/v1/workspaces/{workspace_id}/documents",
        headers=headers,
        json={"title": "Product Spec"},
    )
    assert doc.status_code == 201
    document_id = doc.json()["id"]
    assert doc.json()["title"] == "Product Spec"
    assert doc.json()["version"] == 1

    heading = await client.post(
        f"/api/v1/workspaces/{workspace_id}/documents/{document_id}/blocks",
        headers=headers,
        json={
            "block_type": "heading_1",
            "content": {"text": "Overview"},
        },
    )
    assert heading.status_code == 201
    heading_id = heading.json()["id"]

    paragraph = await client.post(
        f"/api/v1/workspaces/{workspace_id}/documents/{document_id}/blocks",
        headers=headers,
        json={
            "block_type": "paragraph",
            "content": {"text": "This is the intro paragraph."},
            "parent_id": heading_id,
        },
    )
    assert paragraph.status_code == 201
    assert paragraph.json()["parent_id"] == heading_id
    assert paragraph.json()["content"]["text"] == "This is the intro paragraph."

    detail = await client.get(
        f"/api/v1/workspaces/{workspace_id}/documents/{document_id}",
        headers=headers,
    )
    assert detail.status_code == 200
    assert len(detail.json()["blocks"]) == 2


@pytest.mark.asyncio
async def test_update_block_with_optimistic_locking(client: AsyncClient) -> None:
    token = await _register_and_login(client, "block-lock@collabforge.io", "Block Lock")
    workspace_id = await _create_workspace(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    document_id = (
        await client.post(
            f"/api/v1/workspaces/{workspace_id}/documents",
            headers=headers,
            json={"title": "Lock Test"},
        )
    ).json()["id"]

    block = await client.post(
        f"/api/v1/workspaces/{workspace_id}/documents/{document_id}/blocks",
        headers=headers,
        json={"block_type": "todo", "content": {"text": "Ship feature", "checked": False}},
    )
    block_id = block.json()["id"]
    version = block.json()["version"]

    updated = await client.patch(
        f"/api/v1/workspaces/{workspace_id}/documents/{document_id}/blocks/{block_id}",
        headers=headers,
        json={"version": version, "content": {"text": "Ship feature", "checked": True}},
    )
    assert updated.status_code == 200
    assert updated.json()["content"]["checked"] is True
    assert updated.json()["version"] == 2

    conflict = await client.patch(
        f"/api/v1/workspaces/{workspace_id}/documents/{document_id}/blocks/{block_id}",
        headers=headers,
        json={"version": version, "content": {"text": "Stale", "checked": False}},
    )
    assert conflict.status_code == 409


@pytest.mark.asyncio
async def test_non_member_cannot_access_document(client: AsyncClient) -> None:
    owner_token = await _register_and_login(client, "doc-owner@collabforge.io", "Owner")
    outsider_token = await _register_and_login(client, "doc-outsider@collabforge.io", "Outsider")
    workspace_id = await _create_workspace(client, owner_token)

    document_id = (
        await client.post(
            f"/api/v1/workspaces/{workspace_id}/documents",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={"title": "Private Doc"},
        )
    ).json()["id"]

    response = await client.get(
        f"/api/v1/workspaces/{workspace_id}/documents/{document_id}",
        headers={"Authorization": f"Bearer {outsider_token}"},
    )
    assert response.status_code == 403


def test_document_updated_realtime_event(ws_client: TestClient) -> None:
    register = ws_client.post(
        "/api/v1/auth/register",
        json={"email": "doc-ws@collabforge.io", "password": "securepass123", "full_name": "WS Doc"},
    )
    assert register.status_code == 201
    token = ws_client.post(
        "/api/v1/auth/login",
        json={"email": "doc-ws@collabforge.io", "password": "securepass123"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    workspace_id = ws_client.post(
        "/api/v1/workspaces", headers=headers, json={"name": "Realtime Docs"}
    ).json()["id"]
    document_id = ws_client.post(
        f"/api/v1/workspaces/{workspace_id}/documents",
        headers=headers,
        json={"title": "Live Doc"},
    ).json()["id"]

    subscribe_payload = json.dumps(
        {
            "action": "subscribe",
            "room_type": "document",
            "workspace_id": workspace_id,
            "room_id": document_id,
        }
    )

    with ws_client.websocket_connect(f"/ws?token={token}") as ws:
        ws.send_text(subscribe_payload)
        assert json.loads(ws.receive_text())["event"] == "subscribed"

        ws_client.post(
            f"/api/v1/workspaces/{workspace_id}/documents/{document_id}/blocks",
            headers=headers,
            json={"block_type": "paragraph", "content": {"text": "Live edit"}},
        )

        deadline = time.time() + 2.0
        while time.time() < deadline:
            event = json.loads(ws.receive_text())
            if event["event"] == "document.updated":
                assert event["data"]["change_type"] == "block_created"
                assert event["data"]["block"]["content"]["text"] == "Live edit"
                return
            time.sleep(0.05)

        pytest.fail("document.updated event not received")
