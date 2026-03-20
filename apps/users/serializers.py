from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from .models import User
from apps.tenants.models import Tenant
from apps.tenants.serializers import TenantSerializer


# ─── Registration Serializers ─────────────────────────────────

class CompanyRegistrationSerializer(serializers.Serializer):
    company_name = serializers.CharField(max_length=255)
    company_slug = serializers.SlugField(max_length=100)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, validators=[validate_password])
    full_name = serializers.CharField(max_length=255)

    def validate_company_slug(self, value):
        if Tenant.objects.filter(slug=value).exists():
            raise serializers.ValidationError('A company with this slug already exists.')
        return value

    def validate_email(self, value):
        return value.lower()

    def create(self, validated_data):
        tenant = Tenant.objects.create(
            name=validated_data['company_name'],
            slug=validated_data['company_slug'],
        )

        user = User.objects.create_user(
            email=validated_data['email'],
            tenant=tenant,
            password=validated_data['password'],
            full_name=validated_data['full_name'],
            role=User.Role.ADMIN,
        )

        return {'tenant': tenant, 'user': user}


class CompanyRegistrationResponseSerializer(serializers.Serializer):
    company = TenantSerializer()
    admin = serializers.SerializerMethodField()
    tokens = serializers.DictField()

    def get_admin(self, obj):
        return UserSerializer(obj['user']).data


# ─── User Serializers ─────────────────────────────────────────
class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'email', 'full_name', 'role', 'is_active', 'created_at']
        read_only_fields = ['id', 'is_active', 'created_at']


class UserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])

    class Meta:
        model = User
        fields = ['email', 'password', 'full_name', 'role']

    def validate_email(self, value):
        return value.lower()

    def validate(self, attrs):
        tenant = self.context['request'].user.tenant
        email = attrs.get('email')

        if User.objects.filter(tenant=tenant, email=email).exists():
            raise serializers.ValidationError(
                {'email': 'A user with this email already exists in your company.'}
            )
        return attrs

    def create(self, validated_data):
        tenant = self.context['request'].user.tenant
        user = User.objects.create_user(
            tenant=tenant,
            **validated_data,
        )
        return user


class UserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['full_name', 'role', 'is_active']


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True, validators=[validate_password])

    def validate_old_password(self, value):
        if not self.context['request'].user.check_password(value):
            raise serializers.ValidationError('Current password is incorrect.')
        return value



