from django.contrib import admin
from .models import ActivityLog


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ['action', 'entity_type', 'entity_id', 'user', 'tenant', 'created_at']
    list_filter = ['action', 'entity_type', 'tenant']
    readonly_fields = ['id', 'tenant', 'user', 'action', 'entity_type', 'entity_id', 'changes', 'created_at']
