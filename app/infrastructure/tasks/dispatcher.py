"""Celery-backed task dispatcher."""

from uuid import UUID

from app.workers.tasks.notifications import send_mention_notification, send_welcome_email


class CeleryTaskDispatcher:
    """Enqueue work to Celery workers via Redis broker."""

    def enqueue_welcome_email(
        self,
        *,
        user_id: UUID,
        email: str,
        full_name: str,
    ) -> None:
        send_welcome_email.delay(str(user_id), email, full_name)

    def enqueue_mention_notification(
        self,
        *,
        recipient_email: str,
        message_id: UUID,
        channel_id: UUID,
        workspace_id: UUID,
        author_name: str,
        content_preview: str,
    ) -> None:
        send_mention_notification.delay(
            recipient_email=recipient_email,
            message_id=str(message_id),
            channel_id=str(channel_id),
            workspace_id=str(workspace_id),
            author_name=author_name,
            content_preview=content_preview,
        )
