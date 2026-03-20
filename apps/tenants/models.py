import uuid
from django.db import models


class Tenant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, help_text="Company name")
    slug = models.SlugField(max_length=100, unique=True, help_text="URL-safe identifier")
    is_active = models.BooleanField(default=True)
    settings = models.JSONField(default=dict, blank=True, help_text="Tenant-specific configuration")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'tenants_tenant'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['slug'], name='idx_tenant_slug'),
            models.Index(fields=['is_active'], name='idx_tenant_active'),
        ]

    def __str__(self):
        return self.name

