"""Role checks. This module is the only place that decides who holds a role."""
from rest_framework.permissions import SAFE_METHODS, BasePermission


def is_platform_admin(user):
    if not user or not user.is_authenticated:
        return False
    return user.is_staff or user.is_superuser or user.role == 'admin'


def is_official_or_admin(user):
    """Admins, plus officials whose account has been verified."""
    if is_platform_admin(user):
        return True
    return bool(
        user and user.is_authenticated and user.role == 'official' and user.is_verified
    )


class IsPlatformAdmin(BasePermission):
    def has_permission(self, request, view):
        return is_platform_admin(request.user)


class IsOfficialOrAdmin(BasePermission):
    def has_permission(self, request, view):
        return is_official_or_admin(request.user)


class IsOfficialOrAdminOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or is_official_or_admin(request.user)
