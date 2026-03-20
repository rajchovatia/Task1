from django.core.cache import cache
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from django.db import connection


class HealthCheckView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        health = {'status': 'healthy', 'services': {}}

        # Database check
        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
            health['services']['database'] = 'up'
        except Exception:
            health['services']['database'] = 'down'
            health['status'] = 'unhealthy'

        # Redis check
        try:
            cache.set('health_check', 'ok', timeout=10)
            if cache.get('health_check') == 'ok':
                health['services']['redis'] = 'up'
            else:
                health['services']['redis'] = 'down'
                health['status'] = 'unhealthy'
        except Exception:
            health['services']['redis'] = 'down'
            health['status'] = 'unhealthy'

        status_code = 200 if health['status'] == 'healthy' else 503
        return Response(health, status=status_code)
