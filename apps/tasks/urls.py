from django.urls import path
from . import views

urlpatterns = [
    path('my-tasks/', views.MyTasksView.as_view(), name='my-tasks'),

    path('', views.TaskListCreateView.as_view(), name='task-list-create'),
    path('<uuid:task_id>/', views.TaskDetailView.as_view(), name='task-detail'),
]
