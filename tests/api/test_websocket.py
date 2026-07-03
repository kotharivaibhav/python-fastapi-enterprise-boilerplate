"""WebSocket and real-time event tests."""

import json
import time

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect


def _register_and_login(client: TestClient, email: str, name: str) -> str:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "securepass123", "full_name": name},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "securepass123"},
    )
    return login.json()["access_token"]


def _create_workspace(client: TestClient, token: str) -> str:
    response = client.post(
        "/api/v1/workspaces",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Realtime Team"},
    )
    return response.json()["id"]


def test_websocket_rejects_invalid_token(ws_client: TestClient) -> None:
    with (
        ws_client.websocket_connect("/ws?token=invalid-token") as ws,
        pytest.raises(WebSocketDisconnect),
    ):
        ws.receive_text()


def test_subscribe_and_receive_message_created(ws_client: TestClient) -> None:
    token = _register_and_login(ws_client, "ws-msg@collabforge.io", "WS User")
    workspace_id = _create_workspace(ws_client, token)

    channel_response = ws_client.post(
        f"/api/v1/workspaces/{workspace_id}/channels",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "general"},
    )
    channel_id = channel_response.json()["id"]

    with ws_client.websocket_connect(f"/ws?token={token}") as ws:
        ws.send_text(
            json.dumps(
                {
                    "action": "subscribe",
                    "room_type": "channel",
                    "workspace_id": workspace_id,
                    "room_id": channel_id,
                }
            )
        )
        subscribed = json.loads(ws.receive_text())
        assert subscribed["event"] == "subscribed"

        ws_client.post(
            f"/api/v1/workspaces/{workspace_id}/channels/{channel_id}/messages",
            headers={"Authorization": f"Bearer {token}"},
            json={"content": "Real-time hello!"},
        )

        deadline = time.time() + 2.0
        while time.time() < deadline:
            event = json.loads(ws.receive_text())
            if event["event"] == "message.created":
                assert event["data"]["content"] == "Real-time hello!"
                assert event["data"]["channel_id"] == channel_id
                return
            time.sleep(0.05)

        pytest.fail("message.created event not received")


def test_subscribe_board_and_receive_card_moved(ws_client: TestClient) -> None:
    token = _register_and_login(ws_client, "ws-board@collabforge.io", "Board WS")
    workspace_id = _create_workspace(ws_client, token)
    headers = {"Authorization": f"Bearer {token}"}

    board = ws_client.post(
        f"/api/v1/workspaces/{workspace_id}/boards",
        headers=headers,
        json={"name": "Sprint"},
    )
    board_id = board.json()["id"]

    list_a_id = ws_client.post(
        f"/api/v1/workspaces/{workspace_id}/boards/{board_id}/lists",
        headers=headers,
        json={"name": "Todo"},
    ).json()["id"]

    list_b_id = ws_client.post(
        f"/api/v1/workspaces/{workspace_id}/boards/{board_id}/lists",
        headers=headers,
        json={"name": "Done"},
    ).json()["id"]

    card = ws_client.post(
        f"/api/v1/workspaces/{workspace_id}/boards/{board_id}/lists/{list_a_id}/cards",
        headers=headers,
        json={"title": "Move me"},
    )
    card_id = card.json()["id"]
    version = card.json()["version"]

    with ws_client.websocket_connect(f"/ws?token={token}") as ws:
        ws.send_text(
            json.dumps(
                {
                    "action": "subscribe",
                    "room_type": "board",
                    "workspace_id": workspace_id,
                    "room_id": board_id,
                }
            )
        )
        subscribed = json.loads(ws.receive_text())
        assert subscribed["event"] == "subscribed"

        ws_client.patch(
            f"/api/v1/workspaces/{workspace_id}/boards/{board_id}/cards/{card_id}",
            headers=headers,
            json={"version": version, "list_id": list_b_id, "position": 1024},
        )

        deadline = time.time() + 2.0
        while time.time() < deadline:
            event = json.loads(ws.receive_text())
            if event["event"] == "card.moved":
                assert event["data"]["card_id"] == card_id
                assert event["data"]["list_id"] == list_b_id
                assert event["data"]["previous_list_id"] == list_a_id
                return
            time.sleep(0.05)

        pytest.fail("card.moved event not received")


def test_typing_indicator_broadcast(ws_client: TestClient) -> None:
    token_a = _register_and_login(ws_client, "ws-typing-a@collabforge.io", "Typer A")
    token_b = _register_and_login(ws_client, "ws-typing-b@collabforge.io", "Typer B")
    workspace_id = _create_workspace(ws_client, token_a)

    ws_client.post(
        f"/api/v1/workspaces/{workspace_id}/members",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"email": "ws-typing-b@collabforge.io", "role": "member"},
    )

    channel_id = ws_client.post(
        f"/api/v1/workspaces/{workspace_id}/channels",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"name": "typing-room"},
    ).json()["id"]

    subscribe_payload = json.dumps(
        {
            "action": "subscribe",
            "room_type": "channel",
            "workspace_id": workspace_id,
            "room_id": channel_id,
        }
    )
    typing_payload = json.dumps(
        {
            "action": "typing",
            "room_type": "channel",
            "workspace_id": workspace_id,
            "room_id": channel_id,
            "is_typing": True,
        }
    )

    with (
        ws_client.websocket_connect(f"/ws?token={token_a}") as ws_a,
        ws_client.websocket_connect(f"/ws?token={token_b}") as ws_b,
    ):
        ws_a.send_text(subscribe_payload)
        ws_b.send_text(subscribe_payload)
        ws_a.receive_text()
        ws_b.receive_text()

        ws_a.send_text(typing_payload)

        deadline = time.time() + 2.0
        while time.time() < deadline:
            event = json.loads(ws_b.receive_text())
            if event["event"] == "typing":
                assert event["data"]["is_typing"] is True
                return
            time.sleep(0.05)

        pytest.fail("typing event not received")
