"""URLconf used ONLY by test_permissions.py (via override_settings(ROOT_URLCONF=...)).

Dummy views let us test the role guards without depending on modules that are not built yet.
"""
from django.shortcuts import get_object_or_404
from django.urls import path
from rest_framework.response import Response
from rest_framework.views import APIView

from common.permissions import IsActiveUser, IsAdmin, IsCustomer, IsOwner, IsSeller, IsStaffOrAdmin

from .models import Address


def dummy_view(permission):
    class DummyView(APIView):
        permission_classes = [permission]

        def get(self, request):
            return Response({"ok": True})

    return DummyView.as_view()


class OwnedAddressView(APIView):
    permission_classes = [IsOwner]

    def get(self, request, public_id):
        obj = get_object_or_404(Address, public_id=public_id)
        self.check_object_permissions(request, obj)
        return Response({"id": str(obj.public_id)})


urlpatterns = [
    path("any/", dummy_view(IsActiveUser)),
    path("customer/", dummy_view(IsCustomer)),
    path("seller/", dummy_view(IsSeller)),
    path("staff/", dummy_view(IsStaffOrAdmin)),
    path("admin-only/", dummy_view(IsAdmin)),
    path("addresses/<uuid:public_id>/", OwnedAddressView.as_view()),
]
