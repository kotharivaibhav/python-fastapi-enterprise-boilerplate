"""No-op task dispatcher for tests and environments without Celery."""

from uuid import UUID


class NoOpTaskDispatcher:
    def enqueue_welcome_email(
        self,
        *,
        user_id: UUID,
        email: str,
        full_name: str,
    ) -> None:
        return None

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
        return None
