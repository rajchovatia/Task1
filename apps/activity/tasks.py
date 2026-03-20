import logging
from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(
    name='activity.log_activity',
    bind=True,
    max_retries=3,
    default_retry_delay=5,
    acks_late=True,
)
def log_activity_task(self, *, tenant_id, user_id, action, entity_type, entity_id, changes=None):
    from .models import ActivityLog
    try:
        ActivityLog.objects.create(
            tenant_id=tenant_id,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            changes=changes or {},
        )
    except Exception as exc:
        logger.error(f"Activity log failed: {exc}")
        raise self.retry(exc=exc)
