from importlib import import_module

from django.apps import apps as django_apps
from django.test import TestCase

from .models import Seller, SellerMember, User

migration = import_module("apps.accounts.migrations.0002_seed_platform_seller")


class PlatformSellerSeedTests(TestCase):
    def platform_sellers(self):
        return Seller.objects.filter(slug="slicko", is_platform_owned=True)

    def test_exactly_one_platform_seller_exists_after_migrating(self):
        self.assertEqual(self.platform_sellers().count(), 1)
        seller = self.platform_sellers().get()
        self.assertEqual(seller.business_name, "SLICKO")
        self.assertEqual(seller.display_name, "SLICKO")
        self.assertEqual(seller.status, "active")
        self.assertIsNone(seller.owner_user)
        self.assertEqual(Seller.objects.count(), 1)

    def test_seeding_again_is_idempotent(self):
        migration.seed_platform_seller(django_apps, None)
        migration.seed_platform_seller(django_apps, None)
        self.assertEqual(self.platform_sellers().count(), 1)

    def test_seeding_recreates_a_missing_row(self):
        self.platform_sellers().delete()
        migration.seed_platform_seller(django_apps, None)
        self.assertEqual(self.platform_sellers().count(), 1)

    def test_reverse_removes_only_the_platform_seller(self):
        owner = User.objects.create_user(email="s@example.com", password="Str0ng!pass", role="seller")
        other = Seller.objects.create(business_name="B", display_name="B", slug="b", owner_user=owner)
        migration.remove_platform_seller(django_apps, None)
        self.assertEqual(self.platform_sellers().count(), 0)
        self.assertTrue(Seller.objects.filter(pk=other.pk).exists())

    def test_reverse_keeps_the_row_when_something_depends_on_it(self):
        member = User.objects.create_user(email="m@example.com", password="Str0ng!pass", role="seller")
        SellerMember.objects.create(seller=self.platform_sellers().get(), user=member, member_role="staff")
        migration.remove_platform_seller(django_apps, None)
        self.assertEqual(self.platform_sellers().count(), 1)
        self.assertEqual(SellerMember.objects.count(), 1)

    def test_reverse_is_a_noop_when_the_row_is_already_gone(self):
        self.platform_sellers().delete()
        migration.remove_platform_seller(django_apps, None)  # must not raise
