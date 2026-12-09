from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Address, Seller, SellerMember, User


def make_address(user, **kw):
    data = dict(user=user, full_name="Asha Rao", phone="+919876543210", line1="12 MG Road",
                city="Bengaluru", state="Karnataka", state_code="29", postal_code="560001")
    data.update(kw)
    return Address.objects.create(**data)


class UserModelTests(TestCase):
    def test_create_user_with_email_hashes_password(self):
        u = User.objects.create_user(email="a@example.com", password="Str0ng!pass")
        self.assertEqual(u.role, "customer")
        self.assertNotEqual(u.password, "Str0ng!pass")
        self.assertTrue(u.check_password("Str0ng!pass"))
        self.assertIsNotNone(u.public_id)

    def test_phone_only_user_has_unusable_password(self):
        u = User.objects.create_user(phone="+919876543210")
        self.assertFalse(u.has_usable_password())

    def test_user_needs_email_or_phone(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(password="x")

    def test_database_rejects_user_without_contact(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create(first_name="No contact")

    def test_email_is_case_insensitive_unique(self):
        User.objects.create_user(email="Case@Example.com", password="Str0ng!pass")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(email="case@example.com", password="Str0ng!pass")

    def test_invalid_role_rejected_by_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(email="r@example.com", role="hacker")

    def test_superuser_is_admin_and_can_use_admin_site(self):
        u = User.objects.create_superuser(email="root@example.com", password="Str0ng!pass")
        self.assertEqual(u.role, "admin")
        self.assertTrue(u.is_staff and u.is_superuser and u.has_perm("x"))

    def test_customer_is_not_staff(self):
        u = User.objects.create_user(email="c@example.com", password="Str0ng!pass")
        self.assertFalse(u.is_staff)


class AddressModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="u@example.com", password="Str0ng!pass")

    def test_only_one_default_shipping_address_per_user(self):
        make_address(self.user, is_default_shipping=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_address(self.user, is_default_shipping=True)

    def test_two_users_can_each_have_a_default(self):
        other = User.objects.create_user(email="o@example.com", password="Str0ng!pass")
        make_address(self.user, is_default_shipping=True)
        make_address(other, is_default_shipping=True)

    def test_soft_deleted_default_does_not_block_a_new_default(self):
        from django.utils import timezone
        a = make_address(self.user, is_default_shipping=True)
        a.deleted_at = timezone.now()
        a.save()
        make_address(self.user, is_default_shipping=True)


class SellerModelTests(TestCase):
    def test_seller_needs_owner_unless_platform_owned(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Seller.objects.create(business_name="B", display_name="B", slug="b")
        Seller.objects.create(business_name="SLICKO", display_name="SLICKO", slug="slicko", is_platform_owned=True)

    def test_seller_member_composite_key(self):
        u = User.objects.create_user(email="s@example.com", password="Str0ng!pass", role="seller")
        s = Seller.objects.create(business_name="B", display_name="B", slug="b", owner_user=u)
        SellerMember.objects.create(seller=s, user=u, member_role="owner")
        with self.assertRaises(IntegrityError), transaction.atomic():
            SellerMember.objects.create(seller=s, user=u)
