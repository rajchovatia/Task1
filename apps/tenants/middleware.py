import logging
from django.db import connection

logger = logging.getLogger(__name__)

TENANT_EXEMPT_PATHS = [
    '/api/v1/users/auth/',     # register, login, token refresh
    '/api/v1/health/',         # health check
    '/admin/',                 # django admin
]


class TenantMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        if self._is_exempt(request.path):
            return self.get_response(request)

        response = self.get_response(request)

        return response

    def process_view(self, request, view_func, view_args, view_kwargs):
        if self._is_exempt(request.path):
            return None

        if not hasattr(request, 'user') or not request.user.is_authenticated:
            return None

        tenant_id = getattr(request.user, 'tenant_id', None)
        if tenant_id:
            self._set_tenant_in_db(str(tenant_id))

        return None

    def _is_exempt(self, path):
        return any(path.startswith(p) for p in TENANT_EXEMPT_PATHS)

    def _set_tenant_in_db(self, tenant_id):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL app.current_tenant_id = %s", [tenant_id])
        except Exception as e:
            logger.warning(f"Tenant context set failed: {e}")


