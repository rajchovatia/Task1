from django.db import models
from apps.common.models import TenantBaseModel


class ActivityLog(TenantBaseModel):
    ACTION_CHOICES = [
        ('create', 'Create'),
        ('update', 'Update'),
        ('delete', 'Delete'),
        ('assign', 'Assign'),
        ('archive', 'Archive'),
        ('deactivate', 'Deactivate'),
    ]
    user = models.ForeignKey(
        'users.User',
        on_delete=models.SET_NULL,
        null=True,
        related_name='activity_logs',
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    entity_type = models.CharField(max_length=50)  # 'task', 'project', 'user'
    entity_id = models.UUIDField()
    changes = models.JSONField(default=dict, blank=True)

    class Meta(TenantBaseModel.Meta):
        indexes = [
            models.Index(fields=['entity_type', 'entity_id'], name='idx_activity_entity'),
            models.Index(fields=['tenant', 'created_at'], name='idx_activity_tenant_date'),
        ]

    def __str__(self):
        return f"{self.user} {self.action} {self.entity_type} {self.entity_id}"
