
from types import SimpleNamespace
from uuid import uuid4

from django.test import override_settings
from django.utils import timezone

from common.api_testing import ApiTestCase
from common.permissions import (
    IsActiveUser,
    IsAdmin,
    IsCustomer,
    IsOwner,
    IsSeller,
    IsStaffOrAdmin,
    IsSellerMember,
    CanManageSellerProducts,
    CanManageSellerInventory,
    IsSellerOwner,
)

from .models import Seller, SellerMember, User
from .tests import make_address


PASSWORD = "Tr1cky-Horse-Battery"

# Endpoint -> roles that may call it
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
            role: User.objects.create_user(
                email=f"{role}@example.com",
                password=PASSWORD,
                role=role,
            )
            for role in ("customer", "seller", "staff", "admin")
        }

    def test_anonymous_gets_401_everywhere(self):
        for url in ALLOWED:
            self.assertEqual(self.client.get(url).status_code, 401, url)

    def test_every_role_gets_200_or_403_exactly_as_expected(self):
        for url, roles in ALLOWED.items():
            for role, user in self.users.items():
                expected = 200 if role in roles else 403
                got = self.client.get(
                    url,
                    **self.bearer(user),
                ).status_code
                self.assertEqual(got, expected, f"{role} -> {url}")

    def test_customer_gets_403_on_seller_and_staff_and_admin_views(self):
        customer = self.bearer(self.users["customer"])

        for url in ("/seller/", "/staff/", "/admin-only/"):
            self.assertEqual(
                self.client.get(url, **customer).status_code,
                403,
                url,
            )

    def test_staff_is_not_admin(self):
        self.assertEqual(
            self.client.get(
                "/admin-only/",
                **self.bearer(self.users["staff"]),
            ).status_code,
            403,
        )

    def test_deactivated_user_with_a_valid_token_is_rejected(self):
        headers = self.bearer(self.users["customer"])

        User.objects.filter(
            pk=self.users["customer"].pk
        ).update(is_active=False)

        self.assertEqual(
            self.client.get("/customer/", **headers).status_code,
            401,
        )

    def test_permission_classes_check_active_and_deleted_themselves(self):
        # Direct unit check: do not rely on the authenticator
        # having filtered the user first.
        ghost = SimpleNamespace(
            is_authenticated=True,
            is_active=False,
            deleted_at=None,
            role="customer",
            id=1,
        )
        deleted = SimpleNamespace(
            is_authenticated=True,
            is_active=True,
            deleted_at=timezone.now(),
            role="customer",
            id=1,
        )
        live = SimpleNamespace(
            is_authenticated=True,
            is_active=True,
            deleted_at=None,
            role="customer",
            id=1,
        )

        for permission in (
            IsActiveUser,
            IsCustomer,
            IsSeller,
            IsStaffOrAdmin,
            IsAdmin,
            IsOwner,
        ):
            self.assertFalse(
                permission().has_permission(
                    SimpleNamespace(user=ghost),
                    None,
                ),
                permission,
            )
            self.assertFalse(
                permission().has_permission(
                    SimpleNamespace(user=deleted),
                    None,
                ),
                permission,
            )

        self.assertTrue(
            IsCustomer().has_permission(
                SimpleNamespace(user=live),
                None,
            )
        )
        self.assertFalse(
            IsSeller().has_permission(
                SimpleNamespace(user=live),
                None,
            )
        )


@override_settings(ROOT_URLCONF="apps.accounts.permission_test_urls")
class IsOwnerTests(ApiTestCase):
    def setUp(self):
        super().setUp()

        self.owner = User.objects.create_user(
            email="owner@example.com",
            password=PASSWORD,
        )
        self.other = User.objects.create_user(
            email="other@example.com",
            password=PASSWORD,
        )

        self.address = make_address(self.owner)
        self.url = f"/addresses/{self.address.public_id}/"

    def test_owner_can_access_the_object(self):
        response = self.client.get(
            self.url,
            **self.bearer(self.owner),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["id"],
            str(self.address.public_id),
        )

    def test_non_owner_is_forbidden(self):
        self.assertEqual(
            self.client.get(
                self.url,
                **self.bearer(self.other),
            ).status_code,
            403,
        )

    def test_anonymous_gets_401(self):
        self.assertEqual(
            self.client.get(self.url).status_code,
            401,
        )

    def test_missing_object_is_404(self):
        self.assertEqual(
            self.client.get(
                f"/addresses/{uuid4()}/",
                **self.bearer(self.owner),
            ).status_code,
            404,
        )


@override_settings(ROOT_URLCONF="apps.accounts.permission_test_urls")
class SellerMembershipPermissionTests(ApiTestCase):
    def setUp(self):
        super().setUp()

        self.owner = User.objects.create_user(
            email="seller-owner@example.com",
            password=PASSWORD,
            role="seller",
        )
        self.manager = User.objects.create_user(
            email="seller-manager@example.com",
            password=PASSWORD,
            role="customer",
        )
        self.staff = User.objects.create_user(
            email="seller-staff@example.com",
            password=PASSWORD,
            role="staff",
        )
        self.non_member = User.objects.create_user(
            email="seller-outsider@example.com",
            password=PASSWORD,
            role="seller",
        )
        self.admin = User.objects.create_user(
            email="seller-admin@example.com",
            password=PASSWORD,
            role="admin",
        )

        self.seller = Seller.objects.create(
            business_name="Test Seller",
            display_name="Test Seller",
            slug="test-seller",
            owner_user=self.owner,
            status=Seller.Status.ACTIVE,
        )

        SellerMember.objects.create(
            seller=self.seller,
            user=self.owner,
            member_role=SellerMember.MemberRole.OWNER,
        )
        SellerMember.objects.create(
            seller=self.seller,
            user=self.manager,
            member_role=SellerMember.MemberRole.MANAGER,
        )
        SellerMember.objects.create(
            seller=self.seller,
            user=self.staff,
            member_role=SellerMember.MemberRole.STAFF,
        )

        self.view = SimpleNamespace(
            kwargs={"seller_id": self.seller.pk}
        )

    def request_for(self, user):
        return SimpleNamespace(user=user)

    def allowed(self, permission_class, user):
        permission = permission_class()
        return permission.has_permission(
            self.request_for(user),
            self.view,
        )

    def test_owner_can_manage_products_inventory_and_seller(self):
        self.assertTrue(
            self.allowed(CanManageSellerProducts, self.owner)
        )
        self.assertTrue(
            self.allowed(CanManageSellerInventory, self.owner)
        )
        self.assertTrue(
            self.allowed(IsSellerMember, self.owner)
        )
        self.assertTrue(
            self.allowed(IsSellerOwner, self.owner)
        )

    def test_manager_can_manage_products_and_inventory_but_not_own_seller(self):
        self.assertTrue(
            self.allowed(CanManageSellerProducts, self.manager)
        )
        self.assertTrue(
            self.allowed(CanManageSellerInventory, self.manager)
        )
        self.assertTrue(
            self.allowed(IsSellerMember, self.manager)
        )
        self.assertFalse(
            self.allowed(IsSellerOwner, self.manager)
        )

    def test_staff_can_manage_inventory_only(self):
        self.assertFalse(
            self.allowed(CanManageSellerProducts, self.staff)
        )
        self.assertTrue(
            self.allowed(CanManageSellerInventory, self.staff)
        )
        self.assertTrue(
            self.allowed(IsSellerMember, self.staff)
        )
        self.assertFalse(
            self.allowed(IsSellerOwner, self.staff)
        )

    def test_non_member_is_denied(self):
        self.assertFalse(
            self.allowed(IsSellerMember, self.non_member)
        )
        self.assertFalse(
            self.allowed(CanManageSellerProducts, self.non_member)
        )
        self.assertFalse(
            self.allowed(CanManageSellerInventory, self.non_member)
        )
        self.assertFalse(
            self.allowed(IsSellerOwner, self.non_member)
        )

    def test_admin_can_access_active_seller_without_membership(self):
        self.assertTrue(
            self.allowed(IsSellerMember, self.admin)
        )
        self.assertTrue(
            self.allowed(CanManageSellerProducts, self.admin)
        )
        self.assertTrue(
            self.allowed(CanManageSellerInventory, self.admin)
        )
        self.assertTrue(
            self.allowed(IsSellerOwner, self.admin)
        )

    def test_inactive_seller_denies_members_and_admin(self):
        self.seller.status = Seller.Status.SUSPENDED
        self.seller.save(update_fields=["status"])

        for user in (
            self.owner,
            self.manager,
            self.staff,
            self.admin,
        ):
            self.assertFalse(
                self.allowed(IsSellerMember, user)
            )
            self.assertFalse(
                self.allowed(CanManageSellerProducts, user)
            )
            self.assertFalse(
                self.allowed(CanManageSellerInventory, user)
            )

    def test_membership_in_another_seller_does_not_grant_access(self):
        other_owner = User.objects.create_user(
            email="other-owner@example.com",
            password=PASSWORD,
            role="seller",
        )

        other_seller = Seller.objects.create(
            business_name="Other Seller",
            display_name="Other Seller",
            slug="other-seller",
            owner_user=other_owner,
            status=Seller.Status.ACTIVE,
        )

        # This user belongs to another seller, not self.seller.
        SellerMember.objects.create(
            seller=other_seller,
            user=self.non_member,
            member_role=SellerMember.MemberRole.MANAGER,
        )

        self.assertFalse(
            self.allowed(CanManageSellerProducts, self.non_member)
        )
        self.assertFalse(
            self.allowed(CanManageSellerInventory, self.non_member)
        )
        self.assertFalse(
            self.allowed(IsSellerMember, self.non_member)
        )

    def test_object_permission_checks_seller_membership(self):
        permission = CanManageSellerProducts()

        self.assertTrue(
            permission.has_object_permission(
                self.request_for(self.manager),
                self.view,
                self.seller,
            )
        )

        self.assertFalse(
            permission.has_object_permission(
                self.request_for(self.staff),
                self.view,
                self.seller,
            )
        )

    def test_deactivated_and_deleted_users_are_denied(self):
        self.manager.is_active = False
        self.manager.save(update_fields=["is_active"])

        self.assertFalse(
            self.allowed(CanManageSellerProducts, self.manager)
        )

        self.manager.is_active = True
        self.manager.deleted_at = timezone.now()
        self.manager.save(
            update_fields=["is_active", "deleted_at"]
        )

        self.assertFalse(
            self.allowed(CanManageSellerProducts, self.manager)
        )

    def test_owner_membership_must_match_seller_owner_user(self):
        other_owner = User.objects.create_user(
            email="mismatched-owner@example.com",
            password=PASSWORD,
            role="seller",
        )

        SellerMember.objects.create(
            seller=self.seller,
            user=other_owner,
            member_role=SellerMember.MemberRole.OWNER,
        )

        self.assertFalse(
            self.allowed(CanManageSellerProducts, other_owner)
        )
        self.assertFalse(
            self.allowed(IsSellerOwner, other_owner)
        )

    # ---------------------------------------------------------
    # HTTP-level seller permission tests
    # ---------------------------------------------------------

    def test_product_endpoint_checks_seller_membership_over_http(self):
        url = f"/seller-products/{self.seller.pk}/"

        self.assertEqual(
            self.client.get(url, **self.bearer(self.owner)).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(url, **self.bearer(self.manager)).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(url, **self.bearer(self.staff)).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(url, **self.bearer(self.non_member)).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(url, **self.bearer(self.admin)).status_code,
            200,
        )

    def test_inventory_endpoint_checks_seller_membership_over_http(self):
        url = f"/seller-inventory/{self.seller.pk}/"

        self.assertEqual(
            self.client.get(url, **self.bearer(self.owner)).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(url, **self.bearer(self.manager)).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(url, **self.bearer(self.staff)).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(url, **self.bearer(self.non_member)).status_code,
            403,
        )

    def test_product_endpoint_rejects_membership_from_another_seller(self):
        other_owner = User.objects.create_user(
            email="http-other-owner@example.com",
            password=PASSWORD,
            role="seller",
        )

        other_seller = Seller.objects.create(
            business_name="HTTP Other Seller",
            display_name="HTTP Other Seller",
            slug="http-other-seller",
            owner_user=other_owner,
            status=Seller.Status.ACTIVE,
        )

        SellerMember.objects.create(
            seller=other_seller,
            user=self.non_member,
            member_role=SellerMember.MemberRole.MANAGER,
        )

        url = f"/seller-products/{self.seller.pk}/"

        response = self.client.get(
            url,
            **self.bearer(self.non_member),
        )

        self.assertEqual(response.status_code, 403)

    def test_product_object_endpoint_checks_object_permission_over_http(self):
        url = f"/seller-product-object/{self.seller.pk}/"

        manager_response = self.client.get(
            url,
            **self.bearer(self.manager),
        )
        self.assertEqual(manager_response.status_code, 200)

        staff_response = self.client.get(
            url,
            **self.bearer(self.staff),
        )
        self.assertEqual(staff_response.status_code, 403)

    def test_suspended_seller_rejects_admin_over_http(self):
        self.seller.status = Seller.Status.SUSPENDED
        self.seller.save(update_fields=["status"])

        for url in (
            f"/seller-products/{self.seller.pk}/",
            f"/seller-inventory/{self.seller.pk}/",
            f"/seller-product-object/{self.seller.pk}/",
        ):
            response = self.client.get(
                url,
                **self.bearer(self.admin),
            )
            self.assertEqual(response.status_code, 403, url)
