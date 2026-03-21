from django.db import models
from django.core.cache import cache
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from django.shortcuts import get_object_or_404

from .models import User
from .serializers import (
    CompanyRegistrationSerializer,
    UserSerializer,
    UserCreateSerializer,
    UserUpdateSerializer,
    ChangePasswordSerializer,
)
from .permissions import IsAdmin
from apps.common.mixins import TenantQuerysetMixin
from apps.common.pagination import StandardPagination
from apps.activity.utils import log_activity


# ═══════════════════════════════════════════════════════════════
#  AUTH VIEWS (Public + Authenticated)
# ═══════════════════════════════════════════════════════════════

class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = CompanyRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = serializer.save()

        user = result['user']
        refresh = RefreshToken.for_user(user)

        refresh['tenant_id'] = str(user.tenant_id)
        refresh['role'] = user.role
        refresh['full_name'] = user.full_name
        refresh['email'] = user.email

        response_data = {
            'company': {
                'id': str(result['tenant'].id),
                'name': result['tenant'].name,
                'slug': result['tenant'].slug,
            },
            'admin': UserSerializer(user).data,
            'tokens': {
                'access': str(refresh.access_token),
                'refresh': str(refresh),
            },
        }

        return Response(response_data, status=status.HTTP_201_CREATED)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get('refresh')
        if not refresh_token:
            return Response(
                {'error': 'Refresh token is required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response({'message': 'Successfully logged out.'}, status=status.HTTP_200_OK)
        except Exception:
            return Response(
                {'error': 'Invalid or expired token.'},
                status=status.HTTP_400_BAD_REQUEST,
            )


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)

        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save()

        return Response({'message': 'Password changed successfully.'}, status=status.HTTP_200_OK)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cache_key = f'user_profile:{request.user.id}'
        data = cache.get(cache_key)
        if data is None:
            data = UserSerializer(request.user).data
            cache.set(cache_key, data, timeout=300)  # cache 5 min
        return Response(data)


# ═══════════════════════════════════════════════════════════════
#  USER MANAGEMENT VIEWS (Admin Only)
# ═══════════════════════════════════════════════════════════════

class UserListCreateView(TenantQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated, IsAdmin]
    model = User

    def get(self, request):
        users = self.get_tenant_queryset().order_by('-created_at')

        # Search by name or email
        search = request.query_params.get('search', '')
        if search:
            users = users.filter(
                models.Q(full_name__icontains=search) |
                models.Q(email__icontains=search)
            )

        # Filter by role
        role = request.query_params.get('role', '')
        if role:
            users = users.filter(role=role)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(users, request)
        serializer = UserSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = UserCreateSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        # Log activity
        log_activity(
            tenant=request.user.tenant,
            user=request.user,
            action='create',
            entity_type='user',
            entity_id=user.id,
            changes={'email': user.email, 'full_name': user.full_name, 'role': user.role},
        )

        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class UserDetailView(TenantQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated, IsAdmin]
    model = User

    def _get_user(self, user_id):
        return get_object_or_404(self.get_tenant_queryset(), id=user_id)

    def get(self, request, user_id):
        user = self._get_user(user_id)
        return Response(UserSerializer(user).data)

    def patch(self, request, user_id):
        user = self._get_user(user_id)
        old_values = {field: getattr(user, field) for field in request.data if hasattr(user, field)}
        serializer = UserUpdateSerializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        cache.delete(f'user_profile:{user_id}')  # invalidate cached profile

        changes = {}
        for field, old_val in old_values.items():
            new_val = getattr(user, field)
            if str(old_val) != str(new_val):
                changes[field] = {'old': str(old_val), 'new': str(new_val)}

        if changes:
            log_activity(
                tenant=request.user.tenant,
                user=request.user,
                action='update',
                entity_type='user',
                entity_id=user.id,
                changes=changes,
            )

        return Response(UserSerializer(user).data)

    def delete(self, request, user_id):
        user = self._get_user(user_id)

        # Prevent admin from deactivating themselves
        if user.id == request.user.id:
            return Response(
                {'error': 'You cannot deactivate your own account.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user.is_active = False
        user.save(update_fields=['is_active', 'updated_at'])
        cache.delete(f'user_profile:{user_id}')  # invalidate cached profile

        # Log activity
        log_activity(
            tenant=request.user.tenant,
            user=request.user,
            action='deactivate',
            entity_type='user',
            entity_id=user.id,
            changes={'is_active': {'old': True, 'new': False}},
        )

        return Response(
            {'message': f'User {user.email} has been deactivated.'},
            status=status.HTTP_200_OK,
        )






