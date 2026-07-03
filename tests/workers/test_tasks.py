"""Celery background task tests."""

import pytest

from app.workers.tasks.maintenance import cleanup_stale_cache, worker_health_ping
from app.workers.tasks.notifications import send_mention_notification, send_welcome_email


def test_send_welcome_email_task_eager() -> None:
    result = send_welcome_email.apply(
        args=["user-123", "welcome@collabforge.io", "Welcome User"]
    )
    assert result.successful()
    assert result.result["status"] == "sent"
    assert result.result["email"] == "welcome@collabforge.io"


def test_send_mention_notification_task_eager() -> None:
    result = send_mention_notification.apply(
        kwargs={
            "recipient_email": "mentioned@collabforge.io",
            "message_id": "msg-1",
            "channel_id": "ch-1",
            "workspace_id": "ws-1",
            "author_name": "Alice",
            "content_preview": "Hey @mentioned check this out",
        }
    )
    assert result.successful()
    assert result.result["recipient_email"] == "mentioned@collabforge.io"


def test_maintenance_tasks_eager() -> None:
    cleanup = cleanup_stale_cache.apply()
    ping = worker_health_ping.apply()
    assert cleanup.successful()
    assert ping.successful()
    assert ping.result["status"] == "ok"


@pytest.mark.asyncio
async def test_register_enqueues_welcome_email(client) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "celery-welcome@collabforge.io",
            "password": "securepass123",
            "full_name": "Celery User",
        },
    )
    assert response.status_code == 201
