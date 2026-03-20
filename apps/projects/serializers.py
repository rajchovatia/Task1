from rest_framework import serializers
from .models import Project, ProjectMember
from apps.users.models import User


class ProjectSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True)
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            'id', 'name', 'description', 'is_archived',
            'created_by', 'created_by_name', 'member_count',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_by', 'created_at', 'updated_at']

    def get_member_count(self, obj):
        return obj.members.count()


class ProjectCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ['name', 'description']

    def validate_name(self, value):
        tenant = self.context['request'].user.tenant
        if Project.objects.filter(tenant=tenant, name=value).exists():
            raise serializers.ValidationError('A project with this name already exists.')
        return value

    def create(self, validated_data):
        user = self.context['request'].user
        project = Project.objects.create(
            tenant=user.tenant,
            created_by=user,
            **validated_data,
        )
        ProjectMember.objects.create(
            tenant=user.tenant,
            project=project,
            user=user,
        )
        return project


class ProjectUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ['name', 'description', 'is_archived']

    def validate_name(self, value):
        tenant = self.context['request'].user.tenant
        instance = self.instance
        if Project.objects.filter(tenant=tenant, name=value).exclude(id=instance.id).exists():
            raise serializers.ValidationError('A project with this name already exists.')
        return value


# ─── Member Serializers ──────────────────────────────────────
class ProjectMemberSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(source='user.id')
    email = serializers.EmailField(source='user.email')
    full_name = serializers.CharField(source='user.full_name')
    role = serializers.CharField(source='user.role')

    class Meta:
        model = ProjectMember
        fields = ['id', 'user_id', 'email', 'full_name', 'role', 'created_at']


class AddMemberSerializer(serializers.Serializer):
    user_id = serializers.UUIDField()

    def validate_user_id(self, value):
        tenant = self.context['request'].user.tenant

        try:
            user = User.objects.get(id=value, tenant=tenant, is_active=True)
        except User.DoesNotExist:
            raise serializers.ValidationError('User not found in your company.')

        project = self.context['project']
        if ProjectMember.objects.filter(project=project, user=user).exists():
            raise serializers.ValidationError('User is already a member of this project.')

        return value





