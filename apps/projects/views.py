from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404

from .models import Project, ProjectMember
from .serializers import (
    ProjectSerializer,
    ProjectCreateSerializer,
    ProjectUpdateSerializer,
    ProjectMemberSerializer,
    AddMemberSerializer,
)
from apps.users.models import User
from apps.users.permissions import IsAdmin
from apps.common.mixins import TenantQuerysetMixin
from apps.common.pagination import StandardPagination
from apps.activity.utils import log_activity


# ═══════════════════════════════════════════════════════════════
#  PROJECT CRUD
# ═══════════════════════════════════════════════════════════════

class ProjectListCreateView(TenantQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated]
    model = Project

    def get(self, request):
        projects = self.get_tenant_queryset().select_related('created_by')

        is_archived = request.query_params.get('is_archived')
        if is_archived is not None:
            projects = projects.filter(is_archived=is_archived.lower() == 'true')

        search = request.query_params.get('search', '')
        if search:
            projects = projects.filter(name__icontains=search)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(projects, request)
        serializer = ProjectSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        if request.user.role != 'admin':
            return Response(
                {'error': 'Only admins can create projects.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = ProjectCreateSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        project = serializer.save()

        log_activity(
            tenant=request.user.tenant,
            user=request.user,
            action='create',
            entity_type='project',
            entity_id=project.id,
            changes={'name': project.name, 'description': project.description},
        )

        return Response(
            ProjectSerializer(project).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectDetailView(TenantQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated]
    model = Project

    def _get_project(self, project_id):
        return get_object_or_404(
            self.get_tenant_queryset().select_related('created_by'),
            id=project_id,
        )

    def get(self, request, project_id):
        project = self._get_project(project_id)
        return Response(ProjectSerializer(project).data)

    def patch(self, request, project_id):
        if request.user.role != 'admin':
            return Response(
                {'error': 'Only admins can update projects.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        project = self._get_project(project_id)

        old_values = {
            'name': project.name,
            'description': project.description,
        }

        serializer = ProjectUpdateSerializer(
            project, data=request.data, partial=True, context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        changes = {}
        for field in ['name', 'description']:
            new_val = getattr(project, field)
            if new_val != old_values[field]:
                changes[field] = {'old': old_values[field], 'new': new_val}

        if changes:
            log_activity(
                tenant=request.user.tenant,
                user=request.user,
                action='update',
                entity_type='project',
                entity_id=project.id,
                changes=changes,
            )

        return Response(ProjectSerializer(project).data)

    def delete(self, request, project_id):
        if request.user.role != 'admin':
            return Response(
                {'error': 'Only admins can archive projects.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        project = self._get_project(project_id)
        project.is_archived = True
        project.save(update_fields=['is_archived', 'updated_at'])

        # Log activity
        log_activity(
            tenant=request.user.tenant,
            user=request.user,
            action='archive',
            entity_type='project',
            entity_id=project.id,
            changes={'is_archived': {'old': False, 'new': True}},
        )

        return Response({'message': f'Project "{project.name}" has been archived.'})


# ═══════════════════════════════════════════════════════════════
#  PROJECT MEMBER MANAGEMENT
# ═══════════════════════════════════════════════════════════════

class ProjectMemberListAddView(TenantQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated]
    model = Project

    def _get_project(self, project_id):
        return get_object_or_404(self.get_tenant_queryset(), id=project_id)

    def get(self, request, project_id):
        project = self._get_project(project_id)
        members = ProjectMember.objects.filter(
            project=project,
        ).select_related('user').order_by('-created_at')

        serializer = ProjectMemberSerializer(members, many=True)
        return Response(serializer.data)

    def post(self, request, project_id):
        if request.user.role != 'admin':
            return Response(
                {'error': 'Only admins can add members.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        project = self._get_project(project_id)
        serializer = AddMemberSerializer(
            data=request.data,
            context={'request': request, 'project': project},
        )
        serializer.is_valid(raise_exception=True)

        user = User.objects.get(id=serializer.validated_data['user_id'])
        member = ProjectMember.objects.create(
            tenant=request.user.tenant,
            project=project,
            user=user,
        )
        return Response(
            ProjectMemberSerializer(member).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectMemberRemoveView(TenantQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated, IsAdmin]
    model = Project

    def delete(self, request, project_id, user_id):
        project = get_object_or_404(self.get_tenant_queryset(), id=project_id)

        member = ProjectMember.objects.filter(
            project=project, user_id=user_id,
        ).first()

        if not member:
            return Response(
                {'error': 'User is not a member of this project.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        member.delete()
        return Response({'message': 'Member removed from project.'})




