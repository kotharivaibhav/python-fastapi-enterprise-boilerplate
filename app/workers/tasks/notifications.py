"""
Notification background tasks — email and in-app alerts.

Node.js equivalent: BullMQ `notifications` queue processor.
"""

from app.core.logging import get_logger
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(
    bind=True,
    name="app.workers.tasks.notifications.send_welcome_email",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=300,
    max_retries=3,
)
def send_welcome_email(self, user_id: str, email: str, full_name: str) -> dict[str, str]:
    """
    Send a welcome email to a newly registered user.

    Stub implementation — logs the payload. Swap the body for SMTP/SES in production.
    """
    logger.info(
        "welcome_email_sent",
        user_id=user_id,
        email=email,
        full_name=full_name,
        task_id=self.request.id,
    )
    return {"status": "sent", "user_id": user_id, "email": email}


@celery_app.task(
    bind=True,
    name="app.workers.tasks.notifications.send_mention_notification",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=120,
    max_retries=3,
)
def send_mention_notification(
    self,
    *,
    recipient_email: str,
    message_id: str,
    channel_id: str,
    workspace_id: str,
    author_name: str,
    content_preview: str,
) -> dict[str, str]:
    """Notify a user they were @mentioned in a channel message."""
    logger.info(
        "mention_notification_sent",
        recipient_email=recipient_email,
        message_id=message_id,
        channel_id=channel_id,
        workspace_id=workspace_id,
        author_name=author_name,
        content_preview=content_preview[:120],
        task_id=self.request.id,
    )
    return {"status": "sent", "recipient_email": recipient_email, "message_id": message_id}
