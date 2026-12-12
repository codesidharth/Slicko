
"""Shared role and seller-membership permissions."""

from rest_framework.permissions import BasePermission


class IsActiveUser(BasePermission):
    """Require an authenticated, active, non-deleted user."""

    message = "You do not have permission to perform this action."
    roles = None

    def has_permission(self, request, view):
        user = request.user
        if not (
            user
            and user.is_authenticated
            and user.is_active
            and user.deleted_at is None
        ):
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
    """Object-level permission: obj.user_id must match the caller."""

    def has_object_permission(self, request, view, obj):
        return getattr(obj, "user_id", None) == request.user.id


def _get_seller(view, obj=None):
    """
    Resolve a seller from an object or seller URL parameter.

    Supported URL parameters:
      seller_id, seller_pk, seller_slug

    Supported object relationships:
      Seller
      object.seller
      object.product.seller
      object.variant.product.seller
    """
    from apps.accounts.models import Seller

    current = obj

    for _ in range(4):
        if current is None:
            break

        if isinstance(current, Seller):
            return current

        seller = getattr(current, "seller", None)
        if isinstance(seller, Seller):
            return seller

        product = getattr(current, "product", None)
        if product is not None:
            current = product
            continue

        variant = getattr(current, "variant", None)
        if variant is not None:
            current = variant
            continue

        break

    kwargs = getattr(view, "kwargs", {}) or {}

    try:
        if kwargs.get("seller_id") is not None:
            return Seller.objects.filter(pk=kwargs["seller_id"]).first()

        if kwargs.get("seller_pk") is not None:
            return Seller.objects.filter(pk=kwargs["seller_pk"]).first()

        if kwargs.get("seller_slug") is not None:
            return Seller.objects.filter(slug=kwargs["seller_slug"]).first()

    except (TypeError, ValueError):
        return None

    return None


class SellerMembershipPermission(BasePermission):
    """
    Base class for seller-specific permissions.

    Seller status must be active.
    Membership must exist.
    Admins have an explicit override, but cannot access inactive sellers.
    """

    allowed_member_roles = ()

    def has_permission(self, request, view):
        user = request.user

        if not (
            user
            and user.is_authenticated
            and user.is_active
            and user.deleted_at is None
        ):
            return False

        seller = _get_seller(view)

        # Object-level endpoints may resolve the seller later.
        # Their membership will be checked in has_object_permission().
        if seller is None:
            kwargs = getattr(view, "kwargs", {}) or {}

            has_seller_parameter = any(
                key in kwargs
                for key in ("seller_id", "seller_pk", "seller_slug")
            )

            return not has_seller_parameter

        if seller.status != "active":
            return False

        # Explicit administrator override.
        if user.role == "admin":
            return True

        from apps.accounts.models import SellerMember

        membership = SellerMember.objects.filter(
            seller=seller,
            user=user,
        ).first()

        if membership is None:
            return False

        # An owner membership must match the actual seller owner.
        if (
            membership.member_role == "owner"
            and seller.owner_user_id != user.pk
        ):
            return False

        return membership.member_role in self.allowed_member_roles

    def has_object_permission(self, request, view, obj):
        user = request.user
        seller = _get_seller(view, obj)

        if seller is None or seller.status != "active":
            return False

        if user.role == "admin":
            return True

        from apps.accounts.models import SellerMember

        membership = SellerMember.objects.filter(
            seller=seller,
            user=user,
        ).first()

        if membership is None:
            return False

        if (
            membership.member_role == "owner"
            and seller.owner_user_id != user.pk
        ):
            return False

        return membership.member_role in self.allowed_member_roles


class IsSellerMember(SellerMembershipPermission):
    """Allow any valid member of the active seller."""

    allowed_member_roles = ("owner", "manager", "staff")


class CanManageSellerProducts(SellerMembershipPermission):
    """Allow seller owners and managers to manage products and variants."""

    allowed_member_roles = ("owner", "manager")


class CanManageSellerInventory(SellerMembershipPermission):
    """Allow seller owners, managers, and staff to manage inventory."""

    allowed_member_roles = ("owner", "manager", "staff")


class IsSellerOwner(SellerMembershipPermission):
    """Allow only the actual seller owner."""

    allowed_member_roles = ("owner",)

    def has_permission(self, request, view):
        allowed = super().has_permission(request, view)

        if not allowed:
            return False

        seller = _get_seller(view)

        if seller is None or request.user.role == "admin":
            return True

        return seller.owner_user_id == request.user.pk

    def has_object_permission(self, request, view, obj):
        allowed = super().has_object_permission(request, view, obj)

        if not allowed:
            return False

        seller = _get_seller(view, obj)

        if seller is None or request.user.role == "admin":
            return True

        return seller.owner_user_id == request.user.pk
