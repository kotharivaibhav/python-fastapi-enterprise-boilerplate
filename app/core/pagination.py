"""Cursor-based pagination utilities."""

import base64
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class PageCursor:
    """Opaque cursor encoding sort position (created_at + id tie-breaker)."""

    created_at: datetime
    message_id: UUID


def encode_cursor(created_at: datetime, message_id: UUID) -> str:
    payload = {"created_at": created_at.isoformat(), "id": str(message_id)}
    return base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()


def decode_cursor(cursor: str) -> PageCursor:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        data: dict[str, Any] = json.loads(raw)
        return PageCursor(
            created_at=datetime.fromisoformat(data["created_at"]),
            message_id=UUID(data["id"]),
        )
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid cursor") from exc
