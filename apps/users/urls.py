from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .jwt import CustomTokenObtainPairView
from .views import (
    RegisterView, LogoutView, ChangePasswordView,
    UserListCreateView, UserDetailView, MeView,
)

urlpatterns = [
    # ─── Auth ─────────────────────────────────────────────────
    path('auth/register/', RegisterView.as_view(), name='auth-register'),
    path('auth/login/', CustomTokenObtainPairView.as_view(), name='auth-login'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='auth-token-refresh'),
    path('auth/logout/', LogoutView.as_view(), name='auth-logout'),
    path('auth/password/change/', ChangePasswordView.as_view(), name='auth-password-change'),

    # ─── User Management (Admin) ──────────────────────────────
    path('me/', MeView.as_view(), name='user-me'),
    path('', UserListCreateView.as_view(), name='user-list-create'),
    path('<uuid:user_id>/', UserDetailView.as_view(), name='user-detail'),
]
