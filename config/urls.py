from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    # ─── Admin ────────────────────────────────────────────────
    path('admin/', admin.site.urls),

    # ─── API v1 ───────────────────────────────────────────────
    path('api/v1/users/', include('apps.users.urls')),
    path('api/v1/projects/', include('apps.projects.urls')),
    path('api/v1/tasks/', include('apps.tasks.urls')),
    path('api/v1/activity/', include('apps.activity.urls')),

    # ─── Health Check ─────────────────────────────────────────
    path('api/v1/health/', include('apps.common.urls')),
]
