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
        # the real "slicko" platform seller is seeded by migration 0002, so use another slug here
        Seller.objects.create(business_name="Test Platform", display_name="Test Platform", slug="test-platform", is_platform_owned=True)

    def test_seller_member_composite_key(self):
        u = User.objects.create_user(email="s@example.com", password="Str0ng!pass", role="seller")
        s = Seller.objects.create(business_name="B", display_name="B", slug="b", owner_user=u)
        SellerMember.objects.create(seller=s, user=u, member_role="owner")
        with self.assertRaises(IntegrityError), transaction.atomic():
            SellerMember.objects.create(seller=s, user=u)


# ----------------------------------------------------------------------------
# Auth API tests (register / login / refresh / logout / me)
# ----------------------------------------------------------------------------
from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APITestCase

from .models import AuthSession

GOOD_PASSWORD = "Tr1cky-Horse-Battery"


class AuthApiTests(APITestCase):
    def setUp(self):
        cache.clear()  # reset throttle counters between tests
        self.register_url = reverse("auth-register")
        self.login_url = reverse("auth-login")
        self.refresh_url = reverse("auth-refresh")
        self.logout_url = reverse("auth-logout")
        self.me_url = reverse("auth-me")

    def register(self, **kw):
        data = {"email": "asha@example.com", "password": GOOD_PASSWORD, "first_name": "Asha"}
        data.update(kw)
        return self.client.post(self.register_url, data, format="json")

    # --- register ---
    def test_register_success_returns_user_and_tokens(self):
        r = self.register()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["user"]["email"], "asha@example.com")
        self.assertEqual(r.data["user"]["role"], "customer")
        self.assertIn("access", r.data)
        self.assertIn("refresh", r.data)
        self.assertNotIn("password", r.data["user"])
        self.assertEqual(AuthSession.objects.count(), 1)

    def test_register_cannot_choose_own_role(self):
        r = self.register(role="admin")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["user"]["role"], "customer")

    def test_register_duplicate_email_is_case_insensitive(self):
        self.register()
        r = self.register(email="ASHA@Example.com")
        self.assertEqual(r.status_code, 400)
        self.assertIn("email", r.data)

    def test_register_weak_passwords_rejected(self):
        for pw in ["short1", "password", "12345678", "asha@example.com"]:
            cache.clear()
            r = self.register(password=pw)
            self.assertEqual(r.status_code, 400, pw)
            self.assertIn("password", r.data)

    def test_register_missing_and_invalid_fields(self):
        self.assertEqual(self.client.post(self.register_url, {}, format="json").status_code, 400)
        self.assertEqual(self.register(email="not-an-email").status_code, 400)

    def test_register_phone_must_be_e164_and_unique(self):
        self.assertEqual(self.register(phone="9876543210").status_code, 400)
        self.assertEqual(self.register(phone="+919876543210").status_code, 201)
        r = self.register(email="other@example.com", phone="+919876543210")
        self.assertEqual(r.status_code, 400)
        self.assertIn("phone", r.data)

    # --- login ---
    def test_login_success(self):
        self.register()
        r = self.client.post(self.login_url, {"email": "ASHA@example.com", "password": GOOD_PASSWORD}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)
        user = User.objects.get(email="asha@example.com")
        self.assertIsNotNone(user.last_login)
        self.assertEqual(AuthSession.objects.filter(user=user).count(), 2)  # register + login

    def test_login_failures_all_look_the_same(self):
        self.register()
        wrong_pw = self.client.post(self.login_url, {"email": "asha@example.com", "password": "nope-nope-nope"}, format="json")
        no_user = self.client.post(self.login_url, {"email": "ghost@example.com", "password": GOOD_PASSWORD}, format="json")
        self.assertEqual(wrong_pw.status_code, 401)
        self.assertEqual(no_user.status_code, 401)
        self.assertEqual(wrong_pw.data, no_user.data)

    def test_deactivated_and_deleted_users_cannot_login(self):
        self.register()
        user = User.objects.get(email="asha@example.com")
        user.is_active = False
        user.save()
        r = self.client.post(self.login_url, {"email": "asha@example.com", "password": GOOD_PASSWORD}, format="json")
        self.assertEqual(r.status_code, 401)
        from django.utils import timezone
        user.is_active, user.deleted_at = True, timezone.now()
        user.save()
        r = self.client.post(self.login_url, {"email": "asha@example.com", "password": GOOD_PASSWORD}, format="json")
        self.assertEqual(r.status_code, 401)

    def test_login_is_rate_limited(self):
        for _ in range(10):
            self.client.post(self.login_url, {"email": "x@example.com", "password": "bad-bad-bad"}, format="json")
        r = self.client.post(self.login_url, {"email": "x@example.com", "password": "bad-bad-bad"}, format="json")
        self.assertEqual(r.status_code, 429)

    # --- me ---
    def test_me_requires_a_token(self):
        self.assertEqual(self.client.get(self.me_url).status_code, 401)

    def test_me_returns_current_user(self):
        access = self.register().data["access"]
        r = self.client.get(self.me_url, HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["email"], "asha@example.com")

    def test_garbage_token_rejected(self):
        r = self.client.get(self.me_url, HTTP_AUTHORIZATION="Bearer not.a.token")
        self.assertEqual(r.status_code, 401)

    # --- refresh / logout ---
    def test_refresh_rotates_and_old_token_stops_working(self):
        old = self.register().data["refresh"]
        r = self.client.post(self.refresh_url, {"refresh": old}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertNotEqual(r.data["refresh"], old)
        again = self.client.post(self.refresh_url, {"refresh": old}, format="json")
        self.assertEqual(again.status_code, 401)  # reuse of a used refresh token
        ok = self.client.post(self.refresh_url, {"refresh": r.data["refresh"]}, format="json")
        self.assertEqual(ok.status_code, 200)

    def test_refresh_rejects_garbage_and_access_tokens(self):
        reg = self.register().data
        self.assertEqual(self.client.post(self.refresh_url, {"refresh": "junk"}, format="json").status_code, 401)
        self.assertEqual(self.client.post(self.refresh_url, {"refresh": reg["access"]}, format="json").status_code, 401)
        self.assertEqual(self.client.post(self.refresh_url, {}, format="json").status_code, 400)

    def test_logout_revokes_the_session(self):
        refresh = self.register().data["refresh"]
        r = self.client.post(self.logout_url, {"refresh": refresh}, format="json")
        self.assertEqual(r.status_code, 204)
        self.assertEqual(AuthSession.objects.filter(revoked_at__isnull=True).count(), 0)
        after = self.client.post(self.refresh_url, {"refresh": refresh}, format="json")
        self.assertEqual(after.status_code, 401)
        # calling logout again, or with junk, does not crash
        self.assertEqual(self.client.post(self.logout_url, {"refresh": refresh}, format="json").status_code, 204)
        self.assertEqual(self.client.post(self.logout_url, {"refresh": "junk"}, format="json").status_code, 204)

    def test_refresh_fails_for_deactivated_user(self):
        refresh = self.register().data["refresh"]
        User.objects.filter(email="asha@example.com").update(is_active=False)
        self.assertEqual(self.client.post(self.refresh_url, {"refresh": refresh}, format="json").status_code, 401)
