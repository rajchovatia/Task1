from django.db import models
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404

from .models import Task
from .serializers import (
    TaskSerializer,
    TaskCreateSerializer,
    TaskUpdateSerializer,
)
from apps.common.mixins import TenantQuerysetMixin
from apps.common.pagination import StandardPagination
from apps.activity.utils import log_activity


# ═══════════════════════════════════════════════════════════════
#  TASK CRUD
# ═══════════════════════════════════════════════════════════════

class TaskListCreateView(TenantQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated]
    model = Task

    def get(self, request):
        tasks = self.get_tenant_queryset().filter(
            is_deleted=False,
        ).select_related('project', 'assigned_to', 'created_by')

        # Filter by project
        project_id = request.query_params.get('project')
        if project_id:
            tasks = tasks.filter(project_id=project_id)

        # Filter by status
        task_status = request.query_params.get('status')
        if task_status:
            tasks = tasks.filter(status=task_status)

        # Filter by priority
        priority = request.query_params.get('priority')
        if priority:
            tasks = tasks.filter(priority=priority)

        # Filter by assigned_to
        assigned_to = request.query_params.get('assigned_to')
        if assigned_to:
            tasks = tasks.filter(assigned_to_id=assigned_to)

        # Search by title
        search = request.query_params.get('search', '')
        if search:
            tasks = tasks.filter(title__icontains=search)

        # Ordering (default: newest first)
        ordering = request.query_params.get('ordering', '-created_at')
        allowed_ordering = [
            'created_at', '-created_at',
            'due_date', '-due_date',
            'priority', '-priority',
            'status', '-status',
        ]
        if ordering in allowed_ordering:
            tasks = tasks.order_by(ordering)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(tasks, request)
        serializer = TaskSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = TaskCreateSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        task = serializer.save()

        log_activity(
            tenant=request.user.tenant,
            user=request.user,
            action='create',
            entity_type='task',
            entity_id=task.id,
            changes={
                'title': task.title,
                'status': task.status,
                'priority': task.priority,
                'project': str(task.project_id),
                'assigned_to': str(task.assigned_to_id) if task.assigned_to_id else None,
            },
        )

        return Response(
            TaskSerializer(task).data,
            status=status.HTTP_201_CREATED,
        )


class TaskDetailView(TenantQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated]
    model = Task

    def _get_task(self, task_id):
        return get_object_or_404(
            self.get_tenant_queryset().filter(is_deleted=False).select_related(
                'project', 'assigned_to', 'created_by',
            ),
            id=task_id,
        )

    def get(self, request, task_id):
        task = self._get_task(task_id)
        return Response(TaskSerializer(task).data)

    def patch(self, request, task_id):
        task = self._get_task(task_id)

        if not self._can_modify(request.user, task):
            return Response(
                {'error': 'You can only modify tasks you created or are assigned to.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        old_values = {}
        for field in ['status', 'priority', 'title', 'description', 'assigned_to_id', 'due_date']:
            val = getattr(task, field)
            old_values[field] = str(val) if val is not None else None

        serializer = TaskUpdateSerializer(
            task, data=request.data, partial=True, context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        task.refresh_from_db()
        changes = {}
        field_map = {
            'status': 'status', 'priority': 'priority', 'title': 'title',
            'description': 'description', 'assigned_to_id': 'assigned_to', 'due_date': 'due_date',
        }
        for field, label in field_map.items():
            new_val = getattr(task, field)
            new_str = str(new_val) if new_val is not None else None
            if new_str != old_values[field]:
                changes[label] = {'old': old_values[field], 'new': new_str}

        action = 'update'
        if 'assigned_to' in changes:
            action = 'assign'
        elif 'status' in changes:
            action = 'update'

        if changes:
            log_activity(
                tenant=request.user.tenant,
                user=request.user,
                action=action,
                entity_type='task',
                entity_id=task.id,
                changes=changes,
            )

        return Response(TaskSerializer(task).data)

    def delete(self, request, task_id):
        task = self._get_task(task_id)

        # Only admin or creator can delete
        if request.user.role != 'admin' and task.created_by != request.user:
            return Response(
                {'error': 'Only admins or the task creator can delete tasks.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        task.is_deleted = True
        task.save(update_fields=['is_deleted', 'updated_at'])

        # Log activity
        log_activity(
            tenant=request.user.tenant,
            user=request.user,
            action='delete',
            entity_type='task',
            entity_id=task.id,
            changes={'is_deleted': {'old': False, 'new': True}},
        )

        return Response({'message': f'Task "{task.title}" has been deleted.'})

    def _can_modify(self, user, task):
        if user.role == 'admin':
            return True
        return task.created_by == user or task.assigned_to == user


class MyTasksView(TenantQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated]
    model = Task

    def get(self, request):
        tasks = self.get_tenant_queryset().filter(
            assigned_to=request.user,
            is_deleted=False,
        ).select_related('project', 'assigned_to', 'created_by')

        # Filter by status
        task_status = request.query_params.get('status')
        if task_status:
            tasks = tasks.filter(status=task_status)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(tasks, request)
        serializer = TaskSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)





