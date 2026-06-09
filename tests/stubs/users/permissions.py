from rest_framework.permissions import BasePermission


class IsOwnerOrAdmin(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.user.is_admin:
            return True
        if hasattr(obj, 'applicant'):
            return obj.applicant == request.user
        return obj == request.user


class IsApprover(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_approver or request.user.is_admin
