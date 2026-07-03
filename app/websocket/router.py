"""WebSocket routes — mounted at app root (not under /api/v1)."""

from typing import Annotated

from fastapi import APIRouter, Query, WebSocket

router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: Annotated[str, Query(description="JWT access token")],
) -> None:
    """
    Real-time collaboration WebSocket endpoint.

    Connect: ws://host/ws?token=<access_token>

    Client protocol (JSON text frames):
        {"action": "subscribe", "room_type": "channel", "workspace_id": "...", "room_id": "..."}
        {"action": "unsubscribe", "room_type": "channel", "room_id": "..."}
        {"action": "typing", "room_type": "channel", "workspace_id": "...",
         "room_id": "...", "is_typing": true}
    """
    realtime_service = websocket.app.state.realtime_service
    await realtime_service.handle_websocket(websocket, token)
