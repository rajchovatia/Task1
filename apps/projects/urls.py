from django.urls import path
from . import views

urlpatterns = [
    # Project CRUD
    path('', views.ProjectListCreateView.as_view(), name='project-list-create'),
    path('<uuid:project_id>/', views.ProjectDetailView.as_view(), name='project-detail'),

    # Project Members
    path('<uuid:project_id>/members/', views.ProjectMemberListAddView.as_view(), name='project-members'),
    path('<uuid:project_id>/members/<uuid:user_id>/', views.ProjectMemberRemoveView.as_view(), name='project-member-remove'),
]


