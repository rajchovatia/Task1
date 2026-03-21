import logging

logger = logging.getLogger(__name__)


def log_activity(*, tenant, user, action, entity_type, entity_id, changes=None):
    tenant_id = str(tenant.id) if hasattr(tenant, 'id') else str(tenant)
    user_id = str(user.id) if hasattr(user, 'id') else str(user)
    entity_id_str = str(entity_id)

    try:
        from .tasks import log_activity_task

        log_activity_task.delay(
            tenant_id=tenant_id,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id_str,
            changes=changes,
        )
    except Exception as exc:
        logger.warning(f"Celery unavailable, saving activity log synchronously: {exc}")
        from .models import ActivityLog
        ActivityLog.objects.create(
            tenant_id=tenant_id,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id_str,
            changes=changes or {},
        )
