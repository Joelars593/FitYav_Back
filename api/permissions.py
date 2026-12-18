from rest_framework.permissions import BasePermission, SAFE_METHODS


def is_admin_user(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and (user.is_staff or user.is_superuser or user.groups.filter(name='administrador').exists())
    )


class IsOwnerOrAdmin(BasePermission):
    message = 'No tienes permisos para acceder o modificar este registro.'

    def has_object_permission(self, request, view, obj):
        if is_admin_user(request.user):
            return True
        owner_id = getattr(obj, 'user_id', None)
        if owner_id is None:
            return request.method in SAFE_METHODS
        return owner_id == request.user.id