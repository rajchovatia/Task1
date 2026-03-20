from django.db import models
from apps.common.models import TenantBaseModel


class Project(TenantBaseModel):

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default='')
    is_archived = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        'users.User',
        on_delete=models.RESTRICT,
        related_name='created_projects',
    )

    class Meta(TenantBaseModel.Meta):
        db_table = 'projects_project'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'name'],
                name='unique_project_name_per_tenant',
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'is_archived'], name='idx_project_tenant_archived'),
        ]

    def __str__(self):
        return self.name


class ProjectMember(TenantBaseModel):
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='members',
    )
    user = models.ForeignKey(
        'users.User',
        on_delete=models.CASCADE,
        related_name='project_memberships',
    )

    class Meta(TenantBaseModel.Meta):
        db_table = 'projects_projectmember'
        constraints = [
            models.UniqueConstraint(
                fields=['project', 'user'],
                name='unique_project_member',
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'project'], name='idx_projectmember_project'),
        ]

    def __str__(self):
        return f"{self.user.full_name} in {self.project.name}"
