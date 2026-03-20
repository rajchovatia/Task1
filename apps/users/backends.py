from django.contrib.auth.backends import ModelBackend
from .models import User


class TenantAwareAuthBackend(ModelBackend):
    def authenticate(self, request, email=None, password=None, **kwargs):
        if email is None:
            email = kwargs.get('email')
        if email is None:
            return None

        try:
            user = User.objects.get(email=email.lower(), is_active=True)
        except User.DoesNotExist:
            return None
        except User.MultipleObjectsReturned:
            user = User.objects.filter(email=email.lower(), is_active=True).first()
            if user is None:
                return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None

