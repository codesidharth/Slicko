from types import SimpleNamespace
from uuid import uuid4

from django.test import override_settings
from django.utils import timezone

from common.api_testing import ApiTestCase
from common.permissions import IsActiveUser, IsAdmin, IsCustomer, IsOwner, IsSeller, IsStaffOrAdmin

from .models import User
from .tests import make_address

PASSWORD = "Tr1cky-Horse-Battery"

# endpoint -> roles that may call it
ALLOWED = {
    "/any/": {"customer", "seller", "staff", "admin"},
    "/customer/": {"customer"},
    "/seller/": {"seller"},
    "/staff/": {"staff", "admin"},
    "/admin-only/": {"admin"},
}


@override_settings(ROOT_URLCONF="apps.accounts.permission_test_urls")
class RoleGuardTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.users = {
            role: User.objects.create_user(email=f"{role}@example.com", password=PASSWORD, role=role)
            for role in ("customer", "seller", "staff", "admin")
        }

    def test_anonymous_gets_401_everywhere(self):
        for url in ALLOWED:
            self.assertEqual(self.client.get(url).status_code, 401, url)

    def test_every_role_gets_200_or_403_exactly_as_expected(self):
        for url, roles in ALLOWED.items():
            for role, user in self.users.items():
                expected = 200 if role in roles else 403
                got = self.client.get(url, **self.bearer(user)).status_code
                self.assertEqual(got, expected, f"{role} -> {url}")

    def test_customer_gets_403_on_seller_and_staff_and_admin_views(self):
        customer = self.bearer(self.users["customer"])
        for url in ("/seller/", "/staff/", "/admin-only/"):
            self.assertEqual(self.client.get(url, **customer).status_code, 403, url)

    def test_staff_is_not_admin(self):
        self.assertEqual(self.client.get("/admin-only/", **self.bearer(self.users["staff"])).status_code, 403)

    def test_deactivated_user_with_a_valid_token_is_rejected(self):
        headers = self.bearer(self.users["customer"])
        User.objects.filter(pk=self.users["customer"].pk).update(is_active=False)
        self.assertEqual(self.client.get("/customer/", **headers).status_code, 401)

    def test_permission_classes_check_active_and_deleted_themselves(self):
        # Direct unit check: do not rely on the authenticator having filtered the user first.
        ghost = SimpleNamespace(is_authenticated=True, is_active=False, deleted_at=None, role="customer", id=1)
        deleted = SimpleNamespace(is_authenticated=True, is_active=True, deleted_at=timezone.now(), role="customer", id=1)
        live = SimpleNamespace(is_authenticated=True, is_active=True, deleted_at=None, role="customer", id=1)
        for permission in (IsActiveUser, IsCustomer, IsSeller, IsStaffOrAdmin, IsAdmin, IsOwner):
            self.assertFalse(permission().has_permission(SimpleNamespace(user=ghost), None), permission)
            self.assertFalse(permission().has_permission(SimpleNamespace(user=deleted), None), permission)
        self.assertTrue(IsCustomer().has_permission(SimpleNamespace(user=live), None))
        self.assertFalse(IsSeller().has_permission(SimpleNamespace(user=live), None))


@override_settings(ROOT_URLCONF="apps.accounts.permission_test_urls")
class IsOwnerTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.owner = User.objects.create_user(email="owner@example.com", password=PASSWORD)
        self.other = User.objects.create_user(email="other@example.com", password=PASSWORD)
        self.address = make_address(self.owner)
        self.url = f"/addresses/{self.address.public_id}/"

    def test_owner_can_access_the_object(self):
        r = self.client.get(self.url, **self.bearer(self.owner))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["id"], str(self.address.public_id))

    def test_non_owner_is_forbidden(self):
        self.assertEqual(self.client.get(self.url, **self.bearer(self.other)).status_code, 403)

    def test_anonymous_gets_401(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_missing_object_is_404(self):
        self.assertEqual(self.client.get(f"/addresses/{uuid4()}/", **self.bearer(self.owner)).status_code, 404)
