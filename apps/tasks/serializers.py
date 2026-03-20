from rest_framework import serializers
from .models import Task
from apps.users.models import User


class TaskSerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.CharField(
        source='assigned_to.full_name', read_only=True, default=None,
    )
    created_by_name = serializers.CharField(
        source='created_by.full_name', read_only=True,
    )
    project_name = serializers.CharField(
        source='project.name', read_only=True,
    )

    class Meta:
        model = Task
        fields = [
            'id', 'project', 'project_name',
            'title', 'description', 'status', 'priority',
            'assigned_to', 'assigned_to_name',
            'created_by', 'created_by_name',
            'due_date', 'completed_at',
            'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'created_by', 'completed_at', 'created_at', 'updated_at',
        ]


class TaskCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = ['project', 'title', 'description', 'priority', 'assigned_to', 'due_date']

    def validate_project(self, value):
        tenant = self.context['request'].user.tenant
        if value.tenant != tenant:
            raise serializers.ValidationError('Project not found.')
        if value.is_archived:
            raise serializers.ValidationError('Cannot add tasks to an archived project.')
        return value

    def validate_assigned_to(self, value):
        if value is None:
            return value
        tenant = self.context['request'].user.tenant
        if value.tenant != tenant or not value.is_active:
            raise serializers.ValidationError('User not found in your company.')
        return value

    def create(self, validated_data):
        user = self.context['request'].user
        task = Task.objects.create(
            tenant=user.tenant,
            created_by=user,
            **validated_data,
        )
        return task

class TaskUpdateSerializer(serializers.ModelSerializer):

    class Meta:
        model = Task
        fields = ['title', 'description', 'status', 'priority', 'assigned_to', 'due_date']

    def validate_assigned_to(self, value):
        if value is None:
            return value
        tenant = self.context['request'].user.tenant
        if value.tenant != tenant or not value.is_active:
            raise serializers.ValidationError('User not found in your company.')
        return value





