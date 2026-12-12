
from decimal import Decimal

from django.core.management import call_command
from django.db import IntegrityError, transaction, connection
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient


from apps.accounts.models import Seller, SellerMember, User
from .models import (
    Attribute,
    AttributeValue,
    Category,
    Inventory,
    InventoryMovement,
    Product,
    ProductVariant,
    ProductMedia,
    Review,
)
from .services import inventory_availability, recalculate_product_rating


class CatalogModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.seller = Seller.objects.get(slug="slicko")
        cls.category = Category.objects.create(
            name="Test fashion",
            slug="test-fashion",
        )
        cls.product = Product.objects.create(
            seller=cls.seller,
            category=cls.category,
            name="Test product",
            slug="test-product",
            status="active",
        )

    def test_category_path_and_depth(self):
        child = Category.objects.create(
            name="Child",
            slug="child",
            parent=self.category,
        )
        grandchild = Category.objects.create(
            name="Grandchild",
            slug="grandchild",
            parent=child,
        )

        self.assertEqual(child.path, f"{self.category.path}{child.pk}/")
        self.assertEqual(grandchild.depth, 2)

        child.name = "Renamed child"
        child.save()

        self.assertTrue(grandchild.path.startswith(child.path))

    def test_category_move_rewrites_descendant_paths(self):
        other_root = Category.objects.create(
            name="Other root",
            slug="other-root",
        )
        child = Category.objects.create(
            name="Movable",
            slug="movable",
            parent=self.category,
        )
        grandchild = Category.objects.create(
            name="Nested",
            slug="nested",
            parent=child,
        )

        child.parent = other_root
        child.save()

        child.refresh_from_db()
        grandchild.refresh_from_db()

        self.assertTrue(child.path.startswith(other_root.path))
        self.assertTrue(grandchild.path.startswith(child.path))
        self.assertEqual(grandchild.depth, child.depth + 1)

    def test_category_maximum_depth(self):
        parent = self.category

        for index in range(1, 5):
            parent = Category.objects.create(
                name=f"Depth {index}",
                slug=f"depth-{index}",
                parent=parent,
            )

        with self.assertRaises(ValueError):
            Category.objects.create(
                name="Too deep",
                slug="too-deep",
                parent=parent,
            )

    def test_review_rating_must_be_between_one_and_five(self):
        reviewer = User.objects.create_user(
            email="catalog-invalid-rating@example.com",
            password="NotUsable123!",
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Review.objects.create(
                product=self.product,
                user=reviewer,
                rating=6,
                status="published",
            )

    def test_review_unique_per_user_and_product(self):
        reviewer = User.objects.create_user(
            email="catalog-duplicate-review@example.com",
            password="NotUsable123!",
        )

        Review.objects.create(
            product=self.product,
            user=reviewer,
            rating=4,
            status="published",
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Review.objects.create(
                product=self.product,
                user=reviewer,
                rating=3,
                status="pending",
            )

    def test_category_cycle_rejected(self):
        child = Category.objects.create(
            name="Child cycle",
            slug="child-cycle",
            parent=self.category,
        )

        self.category.parent = child

        with self.assertRaises(ValueError):
            self.category.save()

    def test_variant_price_cannot_exceed_mrp(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductVariant.objects.create(
                product=self.product,
                sku="BAD-PRICE",
                mrp=Decimal("10"),
                selling_price=Decimal("11"),
            )

    def test_only_one_default_variant(self):
        ProductVariant.objects.create(
            product=self.product,
            sku="DEFAULT-1",
            mrp=10,
            selling_price=9,
            is_default=True,
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductVariant.objects.create(
                product=self.product,
                sku="DEFAULT-2",
                mrp=10,
                selling_price=9,
                is_default=True,
            )

    def test_inventory_reserved_constraint_and_backorder(self):
        variant = ProductVariant.objects.create(
            product=self.product,
            sku="INV-1",
            mrp=10,
            selling_price=9,
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Inventory.objects.create(
                variant=variant,
                quantity_on_hand=2,
                quantity_reserved=3,
            )

        inventory = Inventory.objects.create(
            variant=variant,
            quantity_on_hand=2,
            quantity_reserved=3,
            allow_backorder=True,
        )

        self.assertEqual(
            inventory_availability(inventory),
            (0, "in_stock", True),
        )

    def test_stock_status(self):
        variant = ProductVariant.objects.create(
            product=self.product,
            sku="INV-2",
            mrp=10,
            selling_price=9,
        )

        inventory = Inventory.objects.create(
            variant=variant,
            quantity_on_hand=4,
            quantity_reserved=0,
            low_stock_threshold=5,
        )

        self.assertEqual(
            inventory_availability(inventory)[1],
            "low_stock",
        )

    def test_review_rating_only_published(self):
        reviewer = User.objects.create_user(
            email="catalog-review-test@example.com",
            password="NotUsable123!",
        )

        pending_reviewer = User.objects.create_user(
            email="catalog-pending@example.com",
            password="NotUsable123!",
        )

        Review.objects.create(
            product=self.product,
            user=reviewer,
            rating=5,
            status="published",
        )

        Review.objects.create(
            product=self.product,
            user=pending_reviewer,
            rating=1,
            status="pending",
        )

        recalculate_product_rating(self.product)
        self.product.refresh_from_db()

        self.assertEqual(self.product.avg_rating, Decimal("5.00"))
        self.assertEqual(self.product.rating_count, 1)


@override_settings(DEBUG=True)
class SeedCatalogCommandTests(TestCase):
    def test_seed_command_is_idempotent(self):
        call_command("seed_catalog")
        first_count = Category.objects.count()

        call_command("seed_catalog")

        self.assertEqual(Category.objects.count(), first_count)



class CatalogPhase4AVerificationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.seller = Seller.objects.get(slug="slicko")
        cls.category = Category.objects.create(
            name="Footwear",
            slug="footwear",
        )

        cls.product_a = Product.objects.create(
            seller=cls.seller,
            category=cls.category,
            name="Trail Runner Pro",
            slug="trail-runner-pro",
            short_description="Cushioned road and trail shoe",
            status=Product.Status.ACTIVE,
        )

        cls.a_cheap = ProductVariant.objects.create(
            product=cls.product_a,
            sku="TR-700",
            name="Size 7",
            mrp=Decimal("900.00"),
            selling_price=Decimal("700.00"),
            is_default=True,
            is_active=True,
        )

        cls.a_mid = ProductVariant.objects.create(
            product=cls.product_a,
            sku="TR-1200",
            name="Size 8",
            mrp=Decimal("1400.00"),
            selling_price=Decimal("1200.00"),
            is_default=False,
            is_active=True,
        )

        cls.a_high = ProductVariant.objects.create(
            product=cls.product_a,
            sku="TR-1600",
            name="Size 9",
            mrp=Decimal("1800.00"),
            selling_price=Decimal("1600.00"),
            is_default=False,
            is_active=True,
        )

        Inventory.objects.create(
            variant=cls.a_cheap,
            quantity_on_hand=0,
            quantity_reserved=0,
            allow_backorder=True,
        )

        Inventory.objects.create(
            variant=cls.a_mid,
            quantity_on_hand=4,
            quantity_reserved=0,
            allow_backorder=False,
        )

        Inventory.objects.create(
            variant=cls.a_high,
            quantity_on_hand=10,
            quantity_reserved=0,
            allow_backorder=False,
        )

        cls.product_b = Product.objects.create(
            seller=cls.seller,
            category=cls.category,
            name="City Walk Loafer",
            slug="city-walk-loafer",
            short_description="Everyday slip-on sneaker",
            status=Product.Status.ACTIVE,
        )

        cls.b_match = ProductVariant.objects.create(
            product=cls.product_b,
            sku="CW-950",
            name="Standard",
            mrp=Decimal("1100.00"),
            selling_price=Decimal("950.00"),
            is_default=True,
            is_active=True,
        )

        cls.b_high = ProductVariant.objects.create(
            product=cls.product_b,
            sku="CW-1400",
            name="Deluxe",
            mrp=Decimal("1600.00"),
            selling_price=Decimal("1400.00"),
            is_default=False,
            is_active=True,
        )

        Inventory.objects.create(
            variant=cls.b_match,
            quantity_on_hand=6,
            quantity_reserved=0,
            allow_backorder=False,
        )

        Inventory.objects.create(
            variant=cls.b_high,
            quantity_on_hand=3,
            quantity_reserved=0,
            allow_backorder=False,
        )

        for i in range(12):
            user = User.objects.create_user(
                email=f"pub-reviewer-{i}@example.com",
                password="StrongPassword123!",
            )

            Review.objects.create(
                product=cls.product_a,
                user=user,
                rating=5,
                title=f"Published {i}",
                body="Great fit",
                status=Review.Status.PUBLISHED,
            )

        for j in range(2):
            user = User.objects.create_user(
                email=f"other-reviewer-{j}@example.com",
                password="StrongPassword123!",
            )

            status_val = (
                Review.Status.PENDING
                if j == 0
                else Review.Status.REJECTED
            )

            Review.objects.create(
                product=cls.product_a,
                user=user,
                rating=1,
                title=f"Moderated {j}",
                body="Should not appear publicly",
                status=status_val,
            )

    def setUp(self):
        self.client = APIClient()

    def test_min_price_only_filter(self):
        response = self.client.get(
            reverse("catalog:product-list"),
            {"min_price": "1500", "page_size": 100},
        )

        self.assertEqual(response.status_code, 200)

        matched_by_slug = {
            item["slug"]: item
            for item in response.data["results"]
            if item["slug"] in {"trail-runner-pro", "city-walk-loafer"}
        }

        self.assertEqual(
            set(matched_by_slug.keys()),
            {"trail-runner-pro"},
        )

        self.assertEqual(
            Decimal(
                str(
                    matched_by_slug["trail-runner-pro"]["variant"]["selling_price"]
                )
            ),
            Decimal("1600.00"),
        )

    def test_max_price_only_filter(self):
        response = self.client.get(
            reverse("catalog:product-list"),
            {"max_price": "950", "page_size": 100},
        )

        self.assertEqual(response.status_code, 200)

        by_slug = {
            item["slug"]: item
            for item in response.data["results"]
            if item["slug"] in {"trail-runner-pro", "city-walk-loafer"}
        }

        self.assertEqual(
            set(by_slug.keys()),
            {"trail-runner-pro", "city-walk-loafer"},
        )

        self.assertEqual(
            Decimal(
                str(by_slug["trail-runner-pro"]["variant"]["selling_price"])
            ),
            Decimal("700.00"),
        )

        self.assertEqual(
            Decimal(
                str(by_slug["city-walk-loafer"]["variant"]["selling_price"])
            ),
            Decimal("950.00"),
        )

    def test_min_price_greater_than_max_price_returns_400(self):
        response = self.client.get(
            reverse("catalog:product-list"),
            {"min_price": "1500", "max_price": "900"},
        )

        self.assertEqual(response.status_code, 400)

    def test_price_filter_selects_cheapest_matching_variant(self):
        response = self.client.get(
            reverse("catalog:product-list"),
            {
                "min_price": "900",
                "max_price": "1500",
                "page_size": 100,
            },
        )

        self.assertEqual(response.status_code, 200)

        by_slug = {
            item["slug"]: item
            for item in response.data["results"]
            if item["slug"] in {"trail-runner-pro", "city-walk-loafer"}
        }

        self.assertEqual(
            set(by_slug.keys()),
            {"trail-runner-pro", "city-walk-loafer"},
        )

        self.assertEqual(
            by_slug["trail-runner-pro"]["variant"]["public_id"],
            str(self.a_mid.public_id),
        )

        self.assertEqual(
            Decimal(
                str(by_slug["trail-runner-pro"]["variant"]["selling_price"])
            ),
            Decimal("1200.00"),
        )

    def test_price_sorting_uses_matching_variants(self):
        response = self.client.get(
            reverse("catalog:product-list"),
            {
                "min_price": "900",
                "max_price": "1500",
                "sort": "price_asc",
                "page_size": 100,
            },
        )

        self.assertEqual(response.status_code, 200)

        fixture_slugs = [
            item["slug"]
            for item in response.data["results"]
            if item["slug"] in {"trail-runner-pro", "city-walk-loafer"}
        ]

        self.assertEqual(
            fixture_slugs,
            ["city-walk-loafer", "trail-runner-pro"],
        )

    def test_backorder_stock_semantics_list_and_detail(self):
        list_response = self.client.get(
            reverse("catalog:product-list"),
            {"page_size": 100},
        )

        self.assertEqual(list_response.status_code, 200)

        item_a = next(
            row
            for row in list_response.data["results"]
            if row["slug"] == "trail-runner-pro"
        )

        self.assertEqual(item_a["variant"]["available_quantity"], 0)
        self.assertFalse(item_a["variant"]["is_in_stock"])
        self.assertTrue(item_a["variant"]["is_orderable"])

        detail_response = self.client.get(
            reverse("catalog:product-detail", kwargs={"slug": "trail-runner-pro"})
        )

        self.assertEqual(detail_response.status_code, 200)

        variants_by_id = {
            variant["public_id"]: variant
            for variant in detail_response.data["variants"]
        }

        cheap_data = variants_by_id[str(self.a_cheap.public_id)]

        self.assertEqual(cheap_data["available_quantity"], 0)
        self.assertFalse(cheap_data["is_in_stock"])
        self.assertTrue(cheap_data["is_orderable"])

    def test_search_behavior_by_database_vendor(self):
        response = self.client.get(
            reverse("catalog:product-list"),
            {"search": "Loafer", "page_size": 100},
        )

        self.assertEqual(response.status_code, 200)

        slugs = [
            row["slug"]
            for row in response.data["results"]
            if row["slug"] == "city-walk-loafer"
        ]

        self.assertEqual(slugs, ["city-walk-loafer"])

        if connection.vendor == "postgresql":
            fts_response = self.client.get(
                reverse("catalog:product-list"),
                {"search": "cushioned", "page_size": 100},
            )

            self.assertEqual(fts_response.status_code, 200)

            self.assertIn(
                "trail-runner-pro",
                [
                    row["slug"]
                    for row in fts_response.data["results"]
                ],
            )

    def test_relevance_sort_requires_search_term(self):
        response = self.client.get(
            reverse("catalog:product-list"),
            {"sort": "relevance"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("sort", response.data)

    def test_relevance_sort_returns_matching_products(self):
        exact_product = Product.objects.create(
            seller=self.seller,
            category=self.category,
            name="Loafer",
            slug="exact-loafer",
            short_description="Classic footwear",
            status=Product.Status.ACTIVE,
        )

        variant = ProductVariant.objects.create(
            product=exact_product,
            sku="EXACT-LOAFER-01",
            name="Standard",
            mrp=Decimal("1200.00"),
            selling_price=Decimal("1000.00"),
            is_default=True,
            is_active=True,
        )

        Inventory.objects.create(
            variant=variant,
            quantity_on_hand=5,
            quantity_reserved=0,
            allow_backorder=False,
        )

        response = self.client.get(
            reverse("catalog:product-list"),
            {
                "search": "Loafer",
                "sort": "relevance",
                "page_size": 100,
            },
        )

        self.assertEqual(response.status_code, 200)

        slugs = [
            item["slug"]
            for item in response.data["results"]
        ]

        self.assertIn("exact-loafer", slugs)
        self.assertIn("city-walk-loafer", slugs)

        if connection.vendor != "postgresql":
            self.assertEqual(slugs[0], "exact-loafer")

    def test_product_detail_only_published_reviews_max_ten(self):
        response = self.client.get(
            reverse("catalog:product-detail", kwargs={"slug": "trail-runner-pro"})
        )

        self.assertEqual(response.status_code, 200)

        reviews = response.data["reviews"]

        self.assertLessEqual(len(reviews), 10)
        self.assertEqual(len(reviews), 10)

        titles = [review["title"] for review in reviews]

        self.assertNotIn("Moderated 0", titles)
        self.assertNotIn("Moderated 1", titles)

class SellerProductMediaAPITests(TestCase):
    """HTTP-level tests for seller product media management."""

    @classmethod
    def setUpTestData(cls):
        # Reuse the seller product test fixtures.
        cls.category = Category.objects.create(
            name="Media Test Category",
            slug="media-test-category",
        )

        cls.owner = User.objects.create_user(
            email="media-owner@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )

        cls.staff = User.objects.create_user(
            email="media-staff@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )

        cls.other_owner = User.objects.create_user(
            email="media-other-owner@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )

        cls.seller = Seller.objects.create(
            owner_user=cls.owner,
            business_name="Media Test Business",
            display_name="Media Seller",
            slug="media-seller-test",
            status=Seller.Status.ACTIVE,
        )

        SellerMember.objects.create(
            seller=cls.seller,
            user=cls.owner,
            member_role=SellerMember.MemberRole.OWNER,
        )

        SellerMember.objects.create(
            seller=cls.seller,
            user=cls.staff,
            member_role=SellerMember.MemberRole.STAFF,
        )

        cls.other_seller = Seller.objects.create(
            owner_user=cls.other_owner,
            business_name="Other Media Business",
            display_name="Other Media Seller",
            slug="other-media-seller-test",
            status=Seller.Status.ACTIVE,
        )

        SellerMember.objects.create(
            seller=cls.other_seller,
            user=cls.other_owner,
            member_role=SellerMember.MemberRole.OWNER,
        )

        cls.product = Product.objects.create(
            seller=cls.seller,
            category=cls.category,
            name="Media Test Product",
            slug="media-test-product",
            status=Product.Status.DRAFT,
        )

        cls.other_product = Product.objects.create(
            seller=cls.seller,
            category=cls.category,
            name="Second Media Product",
            slug="second-media-product",
            status=Product.Status.DRAFT,
        )

        cls.other_seller_product = Product.objects.create(
            seller=cls.other_seller,
            category=cls.category,
            name="Other Seller Media Product",
            slug="other-seller-media-product",
            status=Product.Status.DRAFT,
        )

        cls.variant = ProductVariant.objects.create(
            product=cls.product,
            sku="MEDIA-TEST-001",
            name="Standard",
            mrp=Decimal("1000.00"),
            selling_price=Decimal("900.00"),
            is_default=True,
            is_active=True,
        )

        cls.other_product_variant = ProductVariant.objects.create(
            product=cls.other_product,
            sku="MEDIA-TEST-002",
            name="Standard",
            mrp=Decimal("1000.00"),
            selling_price=Decimal("900.00"),
            is_default=True,
            is_active=True,
        )

        cls.other_seller_variant = ProductVariant.objects.create(
            product=cls.other_seller_product,
            sku="MEDIA-TEST-003",
            name="Standard",
            mrp=Decimal("1000.00"),
            selling_price=Decimal("900.00"),
            is_default=True,
            is_active=True,
        )

    def setUp(self):
        self.client = APIClient()

        self.list_url = reverse(
            "catalog:seller-product-media-list-create",
            kwargs={
                "seller_id": self.seller.pk,
                "public_id": self.product.public_id,
            },
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def detail_url(self, media):
        return reverse(
            "catalog:seller-product-media-detail",
            kwargs={
                "seller_id": self.seller.pk,
                "public_id": self.product.public_id,
                "media_id": media.pk,
            },
        )

    def test_owner_can_add_product_image(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.list_url,
            {
                "media_type": "image",
                "url": "https://example.com/product-image.jpg",
                "alt_text": "Product front image",
                "sort_order": 0,
                "is_primary": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        media = ProductMedia.objects.get(
            product=self.product,
        )

        self.assertEqual(media.url, "https://example.com/product-image.jpg")
        self.assertTrue(media.is_primary)
        self.assertIsNone(media.variant_id)

    def test_manager_or_owner_permission_staff_cannot_add_media(self):
        self.authenticate(self.staff)

        response = self.client.post(
            self.list_url,
            {
                "media_type": "image",
                "url": "https://example.com/staff-image.jpg",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(
            ProductMedia.objects.filter(product=self.product).exists()
        )

    def test_owner_can_list_product_media(self):
        self.authenticate(self.owner)

        ProductMedia.objects.create(
            product=self.product,
            media_type=ProductMedia.MediaType.IMAGE,
            url="https://example.com/list-image.jpg",
        )

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            response.data[0]["url"],
            "https://example.com/list-image.jpg",
        )

    def test_media_cannot_be_added_to_another_sellers_product(self):
        self.authenticate(self.owner)

        url = reverse(
            "catalog:seller-product-media-list-create",
            kwargs={
                "seller_id": self.other_seller.pk,
                "public_id": self.other_seller_product.public_id,
            },
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 403)

    def test_variant_must_belong_to_same_product(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.list_url,
            {
                "variant": self.other_product_variant.pk,
                "media_type": "image",
                "url": "https://example.com/wrong-variant.jpg",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            ProductMedia.objects.filter(product=self.product).exists()
        )

    def test_invalid_url_is_rejected(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.list_url,
            {
                "media_type": "image",
                "url": "not-a-valid-url",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_video_cannot_be_primary(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.list_url,
            {
                "media_type": "video",
                "url": "https://example.com/product-video.mp4",
                "is_primary": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_only_one_primary_image_per_group(self):
        self.authenticate(self.owner)

        first_response = self.client.post(
            self.list_url,
            {
                "media_type": "image",
                "url": "https://example.com/first.jpg",
                "is_primary": True,
            },
            format="json",
        )

        second_response = self.client.post(
            self.list_url,
            {
                "media_type": "image",
                "url": "https://example.com/second.jpg",
                "is_primary": True,
            },
            format="json",
        )

        self.assertEqual(first_response.status_code, 201)
        self.assertEqual(second_response.status_code, 201)

        primary_media = ProductMedia.objects.filter(
            product=self.product,
            variant__isnull=True,
            is_primary=True,
        )

        self.assertEqual(primary_media.count(), 1)
        self.assertEqual(
            primary_media.first().url,
            "https://example.com/second.jpg",
        )

    def test_product_and_variant_primary_images_are_independent(self):
        self.authenticate(self.owner)

        product_response = self.client.post(
            self.list_url,
            {
                "media_type": "image",
                "url": "https://example.com/product-primary.jpg",
                "is_primary": True,
            },
            format="json",
        )

        variant_response = self.client.post(
            self.list_url,
            {
                "variant": self.variant.pk,
                "media_type": "image",
                "url": "https://example.com/variant-primary.jpg",
                "is_primary": True,
            },
            format="json",
        )

        self.assertEqual(product_response.status_code, 201)
        self.assertEqual(variant_response.status_code, 201)

        self.assertEqual(
            ProductMedia.objects.filter(
                product=self.product,
                variant__isnull=True,
                is_primary=True,
            ).count(),
            1,
        )

        self.assertEqual(
            ProductMedia.objects.filter(
                product=self.product,
                variant=self.variant,
                is_primary=True,
            ).count(),
            1,
        )

    def test_owner_can_update_media(self):
        self.authenticate(self.owner)

        media = ProductMedia.objects.create(
            product=self.product,
            media_type=ProductMedia.MediaType.IMAGE,
            url="https://example.com/old-image.jpg",
        )

        response = self.client.patch(
            self.detail_url(media),
            {
                "alt_text": "Updated product image",
                "sort_order": 2,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        media.refresh_from_db()

        self.assertEqual(media.alt_text, "Updated product image")
        self.assertEqual(media.sort_order, 2)

    def test_media_cannot_be_moved_to_another_variant(self):
        self.authenticate(self.owner)

        media = ProductMedia.objects.create(
            product=self.product,
            variant=self.variant,
            media_type=ProductMedia.MediaType.IMAGE,
            url="https://example.com/variant-image.jpg",
        )

        response = self.client.patch(
            self.detail_url(media),
            {
                "variant": self.other_product_variant.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        media.refresh_from_db()
        self.assertEqual(media.variant_id, self.variant.pk)

    def test_setting_new_primary_unsets_previous_primary(self):
        self.authenticate(self.owner)

        first_media = ProductMedia.objects.create(
            product=self.product,
            media_type=ProductMedia.MediaType.IMAGE,
            url="https://example.com/first-primary.jpg",
            is_primary=True,
        )

        second_media = ProductMedia.objects.create(
            product=self.product,
            media_type=ProductMedia.MediaType.IMAGE,
            url="https://example.com/second-primary.jpg",
            is_primary=False,
        )

        response = self.client.patch(
            self.detail_url(second_media),
            {"is_primary": True},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        first_media.refresh_from_db()
        second_media.refresh_from_db()

        self.assertFalse(first_media.is_primary)
        self.assertTrue(second_media.is_primary)

    def test_owner_can_delete_media(self):
        self.authenticate(self.owner)

        media = ProductMedia.objects.create(
            product=self.product,
            media_type=ProductMedia.MediaType.IMAGE,
            url="https://example.com/delete-image.jpg",
        )

        response = self.client.delete(self.detail_url(media))

        self.assertEqual(response.status_code, 204)
        self.assertFalse(
            ProductMedia.objects.filter(pk=media.pk).exists()
        )

    def test_media_from_another_product_is_not_accessible(self):
        self.authenticate(self.owner)

        media = ProductMedia.objects.create(
            product=self.other_product,
            media_type=ProductMedia.MediaType.IMAGE,
            url="https://example.com/other-product-image.jpg",
        )

        response = self.client.patch(
            self.detail_url(media),
            {"alt_text": "Unauthorized update"},
            format="json",
        )

        self.assertEqual(response.status_code, 404)

    def test_client_cannot_supply_protected_fields(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.list_url,
            {
                "media_type": "image",
                "url": "https://example.com/protected-image.jpg",
                "product": self.other_product.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            ProductMedia.objects.filter(product=self.product).exists()
        )

class SellerProductAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(
            name="Seller Test Category",
            slug="seller-test-category",
        )

        # Seller A users.
        cls.owner = User.objects.create_user(
            email="seller-owner@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )

        cls.manager = User.objects.create_user(
            email="seller-manager@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )

        cls.staff = User.objects.create_user(
            email="seller-staff@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )

        cls.seller = Seller.objects.create(
            owner_user=cls.owner,
            business_name="Seller A Business",
            display_name="Seller A",
            slug="seller-a-test",
            status=Seller.Status.ACTIVE,
        )

        SellerMember.objects.create(
            seller=cls.seller,
            user=cls.owner,
            member_role=SellerMember.MemberRole.OWNER,
        )

        SellerMember.objects.create(
            seller=cls.seller,
            user=cls.manager,
            member_role=SellerMember.MemberRole.MANAGER,
        )

        SellerMember.objects.create(
            seller=cls.seller,
            user=cls.staff,
            member_role=SellerMember.MemberRole.STAFF,
        )

        # Seller B users and seller.
        cls.owner_b = User.objects.create_user(
            email="seller-b-owner@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )

        cls.seller_b = Seller.objects.create(
            owner_user=cls.owner_b,
            business_name="Seller B Business",
            display_name="Seller B",
            slug="seller-b-test",
            status=Seller.Status.ACTIVE,
        )

        SellerMember.objects.create(
            seller=cls.seller_b,
            user=cls.owner_b,
            member_role=SellerMember.MemberRole.OWNER,
        )

        cls.non_member = User.objects.create_user(
            email="seller-nonmember@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )

        cls.admin = User.objects.create_user(
            email="seller-admin@example.com",
            password="StrongPassword123!",
            role=User.Role.ADMIN,
        )

        # Existing products for seller isolation tests.
        cls.existing_product = Product.objects.create(
            seller=cls.seller,
            category=cls.category,
            name="Existing Seller Product",
            slug="existing-seller-product",
            status=Product.Status.DRAFT,
        )

        cls.other_seller_product = Product.objects.create(
            seller=cls.seller_b,
            category=cls.category,
            name="Other Seller Product",
            slug="other-seller-product",
            status=Product.Status.ACTIVE,
        )

    def setUp(self):
        self.client = APIClient()
        self.url = reverse(
            "catalog:seller-product-list-create",
            kwargs={"seller_id": self.seller.pk},
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def test_owner_can_list_seller_products(self):
        self.authenticate(self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            response.data[0]["slug"],
            "existing-seller-product",
        )

    def test_manager_can_create_seller_product(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url,
            {
                "name": "Manager Created Product",
                "slug": "manager-created-product",
                "category": self.category.pk,
                "short_description": "Created by a manager",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        product = Product.objects.get(
            slug="manager-created-product"
        )

        self.assertEqual(product.seller, self.seller)
        self.assertEqual(product.status, Product.Status.DRAFT)

    def test_owner_can_create_seller_product(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.url,
            {
                "name": "Owner Created Product",
                "slug": "owner-created-product",
                "category": self.category.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        product = Product.objects.get(
            slug="owner-created-product"
        )

        self.assertEqual(product.seller, self.seller)

    def test_staff_cannot_manage_products(self):
        self.authenticate(self.staff)

        get_response = self.client.get(self.url)

        post_response = self.client.post(
            self.url,
            {
                "name": "Staff Product",
                "slug": "staff-product",
                "category": self.category.pk,
            },
            format="json",
        )

        self.assertEqual(get_response.status_code, 403)
        self.assertEqual(post_response.status_code, 403)

        self.assertFalse(
            Product.objects.filter(slug="staff-product").exists()
        )

    def test_non_member_cannot_manage_seller_products(self):
        self.authenticate(self.non_member)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

    def test_seller_member_cannot_access_another_seller(self):
        self.authenticate(self.owner)

        other_seller_url = reverse(
            "catalog:seller-product-list-create",
            kwargs={"seller_id": self.seller_b.pk},
        )

        response = self.client.get(other_seller_url)

        self.assertEqual(response.status_code, 403)

    def test_admin_can_access_active_seller_products(self):
        self.authenticate(self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

    def test_client_cannot_supply_protected_fields(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.url,
            {
                "name": "Protected Field Product",
                "slug": "protected-field-product",
                "category": self.category.pk,
                "status": Product.Status.ACTIVE,
                "seller": self.seller_b.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        self.assertFalse(
            Product.objects.filter(
                slug="protected-field-product"
            ).exists()
        )



class SellerInventoryAPITests(TestCase):
    """HTTP-level tests for seller inventory management."""

    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(
            name="Inventory Test Category",
            slug="inventory-test-category",
        )

        cls.owner = User.objects.create_user(
            email="inventory-owner@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )

        cls.manager = User.objects.create_user(
            email="inventory-manager@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )

        cls.staff = User.objects.create_user(
            email="inventory-staff@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )

        cls.non_member = User.objects.create_user(
            email="inventory-nonmember@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )

        cls.admin = User.objects.create_user(
            email="inventory-admin@example.com",
            password="StrongPassword123!",
            role=User.Role.ADMIN,
        )

        cls.seller = Seller.objects.create(
            owner_user=cls.owner,
            business_name="Inventory Test Business",
            display_name="Inventory Seller",
            slug="inventory-seller-test",
            status=Seller.Status.ACTIVE,
        )

        SellerMember.objects.create(
            seller=cls.seller,
            user=cls.owner,
            member_role=SellerMember.MemberRole.OWNER,
        )

        SellerMember.objects.create(
            seller=cls.seller,
            user=cls.manager,
            member_role=SellerMember.MemberRole.MANAGER,
        )

        SellerMember.objects.create(
            seller=cls.seller,
            user=cls.staff,
            member_role=SellerMember.MemberRole.STAFF,
        )

        cls.product = Product.objects.create(
            seller=cls.seller,
            category=cls.category,
            name="Inventory Test Product",
            slug="inventory-test-product",
            status=Product.Status.DRAFT,
        )

        cls.variant = ProductVariant.objects.create(
            product=cls.product,
            sku="INVENTORY-TEST-SKU",
            name="Default Variant",
            mrp=Decimal("1000.00"),
            selling_price=Decimal("800.00"),
            cost_price=Decimal("500.00"),
            is_default=True,
            is_active=True,
        )

        cls.other_seller_owner = User.objects.create_user(
            email="inventory-other-owner@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )

        cls.other_seller = Seller.objects.create(
            owner_user=cls.other_seller_owner,
            business_name="Other Inventory Business",
            display_name="Other Inventory Seller",
            slug="other-inventory-seller",
            status=Seller.Status.ACTIVE,
        )

        SellerMember.objects.create(
            seller=cls.other_seller,
            user=cls.other_seller_owner,
            member_role=SellerMember.MemberRole.OWNER,
        )

        cls.other_product = Product.objects.create(
            seller=cls.other_seller,
            category=cls.category,
            name="Other Seller Product",
            slug="other-inventory-product",
            status=Product.Status.DRAFT,
        )

        cls.other_variant = ProductVariant.objects.create(
            product=cls.other_product,
            sku="OTHER-INVENTORY-SKU",
            mrp=Decimal("500.00"),
            selling_price=Decimal("400.00"),
        )

    def setUp(self):
        self.client = APIClient()

        self.inventory_url = reverse(
            "catalog:seller-inventory",
            kwargs={
                "seller_id": self.seller.pk,
                "public_id": self.product.public_id,
                "variant_public_id": self.variant.public_id,
            },
        )

        self.movements_url = reverse(
            "catalog:seller-inventory-movements",
            kwargs={
                "seller_id": self.seller.pk,
                "public_id": self.product.public_id,
                "variant_public_id": self.variant.public_id,
            },
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def create_inventory(self, **kwargs):
        defaults = {
            "variant": self.variant,
            "quantity_on_hand": 20,
            "quantity_reserved": 5,
            "low_stock_threshold": 5,
            "allow_backorder": False,
        }
        defaults.update(kwargs)
        return Inventory.objects.create(**defaults)

    # ---------------------------------------------------------
    # Inventory retrieval
    # ---------------------------------------------------------

    def test_owner_can_retrieve_inventory(self):
        self.authenticate(self.owner)
        self.create_inventory()

        response = self.client.get(self.inventory_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["quantity_on_hand"], 20)
        self.assertEqual(response.data["quantity_reserved"], 5)
        self.assertEqual(response.data["available_quantity"], 15)
        self.assertEqual(response.data["sku"], self.variant.sku)

    def test_manager_can_retrieve_inventory(self):
        self.authenticate(self.manager)
        self.create_inventory()

        response = self.client.get(self.inventory_url)

        self.assertEqual(response.status_code, 200)

    def test_staff_can_retrieve_inventory(self):
        self.authenticate(self.staff)
        self.create_inventory()

        response = self.client.get(self.inventory_url)

        self.assertEqual(response.status_code, 200)

    def test_inventory_is_created_when_missing(self):
        self.authenticate(self.owner)

        self.assertFalse(
            Inventory.objects.filter(variant=self.variant).exists()
        )

        response = self.client.get(self.inventory_url)

        self.assertEqual(response.status_code, 200)

        inventory = Inventory.objects.get(variant=self.variant)

        self.assertEqual(inventory.quantity_on_hand, 0)
        self.assertEqual(inventory.quantity_reserved, 0)
        self.assertEqual(inventory.low_stock_threshold, 5)
        self.assertFalse(inventory.allow_backorder)

    # ---------------------------------------------------------
    # Inventory settings
    # ---------------------------------------------------------

    def test_owner_can_update_inventory_settings(self):
        self.authenticate(self.owner)
        self.create_inventory()

        response = self.client.patch(
            self.inventory_url,
            {
                "low_stock_threshold": 10,
                "allow_backorder": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        inventory = Inventory.objects.get(variant=self.variant)

        self.assertEqual(inventory.low_stock_threshold, 10)
        self.assertTrue(inventory.allow_backorder)

    def test_manager_can_update_inventory_settings(self):
        self.authenticate(self.manager)
        self.create_inventory()

        response = self.client.patch(
            self.inventory_url,
            {
                "low_stock_threshold": 12,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        inventory = Inventory.objects.get(variant=self.variant)

        self.assertEqual(inventory.low_stock_threshold, 12)

    def test_staff_can_update_inventory_settings(self):
        self.authenticate(self.staff)
        self.create_inventory()

        response = self.client.patch(
            self.inventory_url,
            {
                "low_stock_threshold": 8,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

    def test_negative_low_stock_threshold_is_rejected(self):
        self.authenticate(self.owner)
        self.create_inventory()

        response = self.client.patch(
            self.inventory_url,
            {
                "low_stock_threshold": -1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_inventory_settings_cannot_reduce_reserved_stock(self):
        self.authenticate(self.owner)

        self.create_inventory(
            quantity_on_hand=5,
            quantity_reserved=8,
            allow_backorder=True,
        )

        response = self.client.patch(
            self.inventory_url,
            {
                "allow_backorder": False,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        inventory = Inventory.objects.get(variant=self.variant)

        self.assertTrue(inventory.allow_backorder)

    def test_client_cannot_change_physical_stock_through_patch(self):
        self.authenticate(self.owner)
        self.create_inventory(
            quantity_on_hand=20,
            quantity_reserved=5,
        )

        response = self.client.patch(
            self.inventory_url,
            {
                "quantity_on_hand": 100,
                "quantity_reserved": 0,
            },
            format="json",
        )

        # These fields are read-only. DRF ignores them.
        self.assertEqual(response.status_code, 200)

        inventory = Inventory.objects.get(variant=self.variant)

        self.assertEqual(inventory.quantity_on_hand, 20)
        self.assertEqual(inventory.quantity_reserved, 5)

    # ---------------------------------------------------------
    # Stock adjustments
    # ---------------------------------------------------------

    def test_owner_can_increase_stock(self):
        self.authenticate(self.owner)
        self.create_inventory(quantity_on_hand=10)

        response = self.client.post(
            self.inventory_url,
            {
                "change_qty": 15,
                "reason": InventoryMovement.Reason.MANUAL_ADJUSTMENT,
                "note": "Received additional stock",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        inventory = Inventory.objects.get(variant=self.variant)

        self.assertEqual(inventory.quantity_on_hand, 25)

        movement = InventoryMovement.objects.get(
            variant=self.variant
        )

        self.assertEqual(movement.change_qty, 15)
        self.assertEqual(movement.on_hand_after, 25)
        self.assertEqual(
            movement.reason,
            InventoryMovement.Reason.MANUAL_ADJUSTMENT,
        )
        self.assertEqual(movement.created_by, self.owner)

    def test_manager_can_increase_stock(self):
        self.authenticate(self.manager)
        self.create_inventory(quantity_on_hand=10)

        response = self.client.post(
            self.inventory_url,
            {
                "change_qty": 5,
                "reason": InventoryMovement.Reason.MANUAL_ADJUSTMENT,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        inventory = Inventory.objects.get(variant=self.variant)

        self.assertEqual(inventory.quantity_on_hand, 15)

    def test_staff_can_increase_stock(self):
        self.authenticate(self.staff)
        self.create_inventory(quantity_on_hand=10)

        response = self.client.post(
            self.inventory_url,
            {
                "change_qty": 5,
                "reason": InventoryMovement.Reason.MANUAL_ADJUSTMENT,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        inventory = Inventory.objects.get(variant=self.variant)

        self.assertEqual(inventory.quantity_on_hand, 15)

    def test_stock_can_be_decreased(self):
        self.authenticate(self.owner)
        self.create_inventory(
            quantity_on_hand=20,
            quantity_reserved=5,
        )

        response = self.client.post(
            self.inventory_url,
            {
                "change_qty": -5,
                "reason": InventoryMovement.Reason.DAMAGE,
                "note": "Damaged stock",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        inventory = Inventory.objects.get(variant=self.variant)

        self.assertEqual(inventory.quantity_on_hand, 15)

        movement = InventoryMovement.objects.get(
            variant=self.variant
        )

        self.assertEqual(movement.change_qty, -5)
        self.assertEqual(movement.on_hand_after, 15)

    def test_zero_stock_adjustment_is_rejected(self):
        self.authenticate(self.owner)
        self.create_inventory()

        response = self.client.post(
            self.inventory_url,
            {
                "change_qty": 0,
                "reason": InventoryMovement.Reason.MANUAL_ADJUSTMENT,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        self.assertFalse(
            InventoryMovement.objects.filter(
                variant=self.variant
            ).exists()
        )

    def test_stock_cannot_become_negative(self):
        self.authenticate(self.owner)
        self.create_inventory(
            quantity_on_hand=5,
            quantity_reserved=0,
        )

        response = self.client.post(
            self.inventory_url,
            {
                "change_qty": -10,
                "reason": InventoryMovement.Reason.DAMAGE,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        inventory = Inventory.objects.get(variant=self.variant)

        self.assertEqual(inventory.quantity_on_hand, 5)

        self.assertFalse(
            InventoryMovement.objects.filter(
                variant=self.variant
            ).exists()
        )

    def test_stock_cannot_be_reduced_below_reserved_quantity(self):
        self.authenticate(self.owner)
        self.create_inventory(
            quantity_on_hand=10,
            quantity_reserved=7,
            allow_backorder=False,
        )

        response = self.client.post(
            self.inventory_url,
            {
                "change_qty": -5,
                "reason": InventoryMovement.Reason.DAMAGE,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        inventory = Inventory.objects.get(variant=self.variant)

        self.assertEqual(inventory.quantity_on_hand, 10)

        self.assertFalse(
            InventoryMovement.objects.filter(
                variant=self.variant
            ).exists()
        )

    def test_stock_can_be_reduced_below_reserved_with_backorders(self):
        self.authenticate(self.owner)
        self.create_inventory(
            quantity_on_hand=10,
            quantity_reserved=7,
            allow_backorder=True,
        )

        response = self.client.post(
            self.inventory_url,
            {
                "change_qty": -5,
                "reason": InventoryMovement.Reason.DAMAGE,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        inventory = Inventory.objects.get(variant=self.variant)

        self.assertEqual(inventory.quantity_on_hand, 5)
        self.assertEqual(inventory.quantity_reserved, 7)

    def test_disallowed_movement_reason_is_rejected(self):
        self.authenticate(self.owner)
        self.create_inventory()

        response = self.client.post(
            self.inventory_url,
            {
                "change_qty": 5,
                "reason": InventoryMovement.Reason.SALE,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        self.assertEqual(
            Inventory.objects.get(variant=self.variant).quantity_on_hand,
            20,
        )

        self.assertFalse(
            InventoryMovement.objects.filter(
                variant=self.variant
            ).exists()
        )

    # ---------------------------------------------------------
    # Movement history
    # ---------------------------------------------------------

    def test_owner_can_view_inventory_movements(self):
        self.authenticate(self.owner)
        self.create_inventory()

        InventoryMovement.objects.create(
            variant=self.variant,
            change_qty=10,
            on_hand_after=30,
            reason=InventoryMovement.Reason.MANUAL_ADJUSTMENT,
            note="First adjustment",
            created_by=self.owner,
        )

        response = self.client.get(self.movements_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["change_qty"],
            10,
        )

    def test_manager_can_view_inventory_movements(self):
        self.authenticate(self.manager)

        response = self.client.get(self.movements_url)

        self.assertEqual(response.status_code, 200)

    def test_staff_can_view_inventory_movements(self):
        self.authenticate(self.staff)

        response = self.client.get(self.movements_url)

        self.assertEqual(response.status_code, 200)

    def test_movement_history_is_scoped_to_requested_variant(self):
        self.authenticate(self.owner)

        self.create_inventory()

        other_movement = InventoryMovement.objects.create(
            variant=self.other_variant,
            change_qty=10,
            on_hand_after=10,
            reason=InventoryMovement.Reason.MANUAL_ADJUSTMENT,
            created_by=self.other_seller_owner,
        )

        response = self.client.get(self.movements_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)

        self.assertTrue(
            InventoryMovement.objects.filter(
                pk=other_movement.pk
            ).exists()
        )

    # ---------------------------------------------------------
    # Authorization and seller isolation
    # ---------------------------------------------------------

    def test_non_member_cannot_access_inventory(self):
        self.authenticate(self.non_member)

        response = self.client.get(self.inventory_url)

        self.assertEqual(response.status_code, 403)

    def test_non_member_cannot_adjust_inventory(self):
        self.authenticate(self.non_member)
        self.create_inventory()

        response = self.client.post(
            self.inventory_url,
            {
                "change_qty": 10,
                "reason": InventoryMovement.Reason.MANUAL_ADJUSTMENT,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)

        inventory = Inventory.objects.get(variant=self.variant)

        self.assertEqual(inventory.quantity_on_hand, 20)

    def test_non_member_cannot_view_movement_history(self):
        self.authenticate(self.non_member)

        response = self.client.get(self.movements_url)

        self.assertEqual(response.status_code, 403)

    def test_seller_cannot_access_another_sellers_inventory(self):
        self.authenticate(self.owner)

        other_url = reverse(
            "catalog:seller-inventory",
            kwargs={
                "seller_id": self.other_seller.pk,
                "public_id": self.other_product.public_id,
                "variant_public_id": self.other_variant.public_id,
            },
        )

        response = self.client.get(other_url)

        self.assertEqual(response.status_code, 403)

    def test_admin_can_access_active_seller_inventory(self):
        self.authenticate(self.admin)
        self.create_inventory()

        response = self.client.get(self.inventory_url)

        self.assertEqual(response.status_code, 200)


def test_suspended_seller_inventory_is_not_accessible(self):
    self.authenticate(self.owner)
    self.create_inventory()

    self.seller.status = Seller.Status.SUSPENDED
    self.seller.save(update_fields=["status"])

    response = self.client.get(self.inventory_url)

    self.assertEqual(response.status_code, 403)
