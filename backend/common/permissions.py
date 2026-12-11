"""Role guards shared by every module (catalog, cart, orders, admin, ...).

Every class requires an authenticated, active, non-deleted user. Anonymous callers get 401
(the JWT authenticator supplies the WWW-Authenticate header); a signed-in user with the wrong
role gets 403.

    class SellerProductsView(APIView):
        permission_classes = [IsSeller]

    class MyThingView(RetrieveAPIView):
        permission_classes = [IsCustomer, IsOwner]   # object-level check runs in get_object()
"""
from rest_framework.permissions import BasePermission


class IsActiveUser(BasePermission):
    """Any signed-in user whose account is active. Base class for the role guards below."""

    message = "You do not have permission to perform this action."
    roles = None  # None = every role is allowed

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active and user.deleted_at is None):
            return False
        return self.roles is None or user.role in self.roles


class IsCustomer(IsActiveUser):
    roles = ("customer",)


class IsSeller(IsActiveUser):
    roles = ("seller",)


class IsStaffOrAdmin(IsActiveUser):
    roles = ("staff", "admin")


class IsAdmin(IsActiveUser):
    roles = ("admin",)


class IsOwner(IsActiveUser):
    """Object-level: the object must belong to the caller (obj.user_id == request.user.id).

    For endpoints that must not reveal whether an object exists (e.g. addresses), filter the
    queryset by user and return 404 instead of relying on this class.
    """

    def has_object_permission(self, request, view, obj):
        return getattr(obj, "user_id", None) == request.user.id
