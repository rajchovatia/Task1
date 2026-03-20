import logging
from .models import ActivityLog

logger = logging.getLogger(__name__)


def log_activity(*, tenant, user, action, entity_type, entity_id, changes=None):
    try:
        from .tasks import log_activity_task

        log_activity_task.delay(
            tenant_id=str(tenant.id) if hasattr(tenant, 'id') else str(tenant),
            user_id=str(user.id) if hasattr(user, 'id') else str(user),
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            changes=changes,
        )
    except Exception as exc:
        # Fallback: if Redis/Celery is down, save synchronously
        logger.warning(f"Celery unavailable, saving activity log synchronously: {exc}")
        ActivityLog.objects.create(
            tenant=tenant,
            user=user,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            changes=changes or {},
        )
