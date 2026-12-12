
"""Test-only URLconf for permission tests."""

from django.shortcuts import get_object_or_404
from django.urls import path

from rest_framework.response import Response
from rest_framework.views import APIView

from common.permissions import (
    IsActiveUser,
    IsAdmin,
    IsCustomer,
    IsOwner,
    IsSeller,
    IsStaffOrAdmin,
    CanManageSellerProducts,
    CanManageSellerInventory,
)

from .models import Address, Seller


def dummy_view(permission):
    class DummyView(APIView):
        permission_classes = [permission]

        def get(self, request, **kwargs):
            return Response({"ok": True})

    return DummyView.as_view()


class OwnedAddressView(APIView):
    permission_classes = [IsOwner]

    def get(self, request, public_id):
        obj = get_object_or_404(Address, public_id=public_id)
        self.check_object_permissions(request, obj)

        return Response({"id": str(obj.public_id)})


class SellerObjectPermissionView(APIView):
    permission_classes = [CanManageSellerProducts]

    def get(self, request, seller_id):
        seller = get_object_or_404(Seller, pk=seller_id)

        # Explicitly execute object-level permission checks.
        self.check_object_permissions(request, seller)

        return Response({
            "seller_id": seller.pk,
            "business_name": seller.business_name,
        })


urlpatterns = [
    path("any/", dummy_view(IsActiveUser)),
    path("customer/", dummy_view(IsCustomer)),
    path("seller/", dummy_view(IsSeller)),
    path("staff/", dummy_view(IsStaffOrAdmin)),
    path("admin-only/", dummy_view(IsAdmin)),

    path("addresses/<uuid:public_id>/", OwnedAddressView.as_view()),

    path(
        "seller-products/<int:seller_id>/",
        dummy_view(CanManageSellerProducts),
    ),
    path(
        "seller-inventory/<int:seller_id>/",
        dummy_view(CanManageSellerInventory),
    ),
    path(
        "seller-product-object/<int:seller_id>/",
        SellerObjectPermissionView.as_view(),
    ),
]
