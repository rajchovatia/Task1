from rest_framework import serializers
from .models import ActivityLog

class ActivityLogSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()

    class Meta:
        model = ActivityLog
        fields = ['id', 'action', 'entity_type', 'entity_id', 'user', 'changes', 'created_at']

    def get_user(self, obj):
        if obj.user:
            return {
                'id': str(obj.user.id),
                'full_name': obj.user.full_name,
            }
        return None


