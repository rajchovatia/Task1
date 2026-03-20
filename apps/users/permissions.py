from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsAdmin(BasePermission):
    message = 'Only admins can perform this action.'

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == 'admin'
        )


class IsAdminOrReadOnly(BasePermission):
    message = 'Only admins can modify this resource.'

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return request.user and request.user.is_authenticated
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == 'admin'
        )


class IsTaskOwnerOrAssignee(BasePermission):
    message = 'You can only modify tasks you created or are assigned to.'

    def has_object_permission(self, request, view, obj):
        if request.user.role == 'admin':
            return True
        return (
            obj.created_by == request.user
            or obj.assigned_to == request.user
        )
