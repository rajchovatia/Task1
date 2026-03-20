from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import ActivityLog
from .serializers import ActivityLogSerializer
from apps.common.mixins import TenantQuerysetMixin
from apps.common.pagination import StandardPagination


class ActivityLogListView(TenantQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated]
    model = ActivityLog

    def get(self, request):
        logs = self.get_tenant_queryset().select_related('user')

        entity_type = request.query_params.get('entity_type')
        if entity_type:
            logs = logs.filter(entity_type=entity_type)

        entity_id = request.query_params.get('entity_id')
        if entity_id:
            logs = logs.filter(entity_id=entity_id)

        action = request.query_params.get('action')
        if action:
            logs = logs.filter(action=action)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(logs, request)
        serializer = ActivityLogSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

