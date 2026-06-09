"""Permission helpers used by ``applications.views``.

We provide minimal implementations so that the test settings can wire DRF
without depending on the original project's permission code.
"""

from rest_framework import permissions


class IsOwnerOrAdmin(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if getattr(user, 'is_admin', False):
            return True
        return getattr(obj, 'applicant_id', None) == user.id


class IsApprover(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (
            getattr(user, 'is_approver', False) or getattr(user, 'is_admin', False)
        ))
