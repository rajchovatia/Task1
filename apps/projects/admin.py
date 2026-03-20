from django.contrib import admin
from .models import Project, ProjectMember


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ['name', 'tenant', 'created_by', 'is_archived', 'created_at']
    list_filter = ['is_archived', 'tenant']
    search_fields = ['name']


@admin.register(ProjectMember)
class ProjectMemberAdmin(admin.ModelAdmin):
    list_display = ['project', 'user', 'tenant', 'created_at']
    list_filter = ['tenant']
