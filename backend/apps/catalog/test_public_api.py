"""
Module 2 verification tests: public catalog filtering (brand, category, price,
search, sorting, pagination — alone and combined), the public brands API,
category visibility, seller variant management and product archiving.
"""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import Seller, SellerMember, User

from .models import Brand, Category, Inventory, Product, ProductVariant


def make_product(seller, category, brand, name, slug, price, **extra):
    product = Product.objects.create(
        seller=seller,
        category=category,
        brand=brand,
        name=name,
        slug=slug,
        short_description=f"{name} short description",
        status=extra.pop("status", Product.Status.ACTIVE),
        **extra,
    )
    variant = ProductVariant.objects.create(
        product=product,
        sku=f"SKU-{slug}".upper(),
        name="Standard",
        mrp=Decimal(price) + Decimal("100.00"),
        selling_price=Decimal(price),
        is_default=True,
        is_active=True,
    )
    Inventory.objects.create(variant=variant, quantity_on_hand=10)
    return product


class PublicCatalogFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.seller = Seller.objects.get(slug="slicko")

        cls.fashion = Category.objects.create(name="Fashion", slug="fashion")
        cls.shirts = Category.objects.create(
            name="Shirts", slug="shirts", parent=cls.fashion
        )
        cls.home = Category.objects.create(name="Home", slug="home")
        cls.hidden = Category.objects.create(
            name="Hidden", slug="hidden", is_active=False
        )
        cls.under_hidden = Category.objects.create(
            name="Under hidden", slug="under-hidden", parent=cls.hidden
        )

        cls.urban = Brand.objects.create(name="Urban Loom", slug="urban-loom")
        cls.north = Brand.objects.create(name="Northstar", slug="northstar")
        cls.empty_brand = Brand.objects.create(name="No Stock", slug="no-stock")
        cls.retired = Brand.objects.create(
            name="Retired", slug="retired", is_active=False
        )

        make_product(cls.seller, cls.shirts, cls.urban, "Linen Shirt", "linen-shirt", "800.00")
        make_product(cls.seller, cls.shirts, cls.north, "Denim Shirt", "denim-shirt", "1500.00")
        make_product(cls.seller, cls.fashion, cls.urban, "Cotton Jacket", "cotton-jacket", "3000.00")
        make_product(cls.seller, cls.home, cls.urban, "Ceramic Vase", "ceramic-vase", "500.00")
        make_product(cls.seller, cls.shirts, cls.retired, "Retired Brand Tee", "retired-tee", "900.00")

        # Never visible publicly.
        make_product(
            cls.seller, cls.shirts, cls.urban, "Draft Shirt", "draft-shirt",
            "700.00", status=Product.Status.DRAFT,
        )
        make_product(cls.seller, cls.hidden, cls.urban, "Hidden Shirt", "hidden-shirt", "650.00")
        make_product(cls.seller, cls.under_hidden, cls.urban, "Nested Hidden Shirt", "nested-hidden-shirt", "650.00")

        # Active product whose only variant is inactive: not purchasable.
        no_variant = make_product(
            cls.seller, cls.shirts, cls.north, "Variantless Shirt", "variantless-shirt", "400.00"
        )
        no_variant.variants.update(is_active=False)

    def setUp(self):
        self.client = APIClient()
        self.products_url = reverse("catalog:product-list")
        self.brands_url = reverse("catalog:brand-list")

    def names(self, response):
        return [item["name"] for item in response.json()["results"]]

    # ------------------------------------------------------------------ brands API

    def test_brand_list_contains_only_brands_with_public_products(self):
        response = self.client.get(self.brands_url)

        self.assertEqual(response.status_code, 200)
        by_slug = {item["slug"]: item for item in response.json()}

        self.assertEqual(set(by_slug), {"urban-loom", "northstar"})
        # Draft, hidden-category and inactive-brand products are not counted.
        self.assertEqual(by_slug["urban-loom"]["product_count"], 3)
        self.assertEqual(by_slug["northstar"]["product_count"], 1)

    def test_brand_list_is_sorted_by_name(self):
        names = [item["name"] for item in self.client.get(self.brands_url).json()]
        self.assertEqual(names, sorted(names))

    def test_brand_list_is_public_and_exposes_only_safe_fields(self):
        item = self.client.get(self.brands_url).json()[0]
        self.assertEqual(
            set(item), {"id", "name", "slug", "logo_url", "product_count"}
        )

    def test_brand_list_can_be_scoped_to_a_category_subtree(self):
        fashion = {
            item["slug"]: item["product_count"]
            for item in self.client.get(self.brands_url, {"category": "fashion"}).json()
        }
        self.assertEqual(fashion, {"urban-loom": 2, "northstar": 1})

        home = self.client.get(self.brands_url, {"category": "home"}).json()
        self.assertEqual([item["slug"] for item in home], ["urban-loom"])

    def test_brand_list_can_be_scoped_to_a_search_term(self):
        shirt = {
            item["slug"]: item["product_count"]
            for item in self.client.get(self.brands_url, {"search": "shirt"}).json()
        }
        self.assertEqual(shirt, {"urban-loom": 1, "northstar": 1})

        vase = self.client.get(self.brands_url, {"search": "vase"}).json()
        self.assertEqual([item["slug"] for item in vase], ["urban-loom"])

        combined = self.client.get(
            self.brands_url, {"search": "shirt", "category": "shirts"}
        ).json()
        self.assertEqual({item["slug"] for item in combined}, {"urban-loom", "northstar"})

        self.assertEqual(
            self.client.get(self.brands_url, {"search": "zzzz"}).json(), []
        )

    def test_brand_list_rejects_unknown_and_inactive_categories(self):
        self.assertEqual(
            self.client.get(self.brands_url, {"category": "missing"}).status_code, 404
        )
        self.assertEqual(
            self.client.get(self.brands_url, {"category": "hidden"}).status_code, 400
        )

    # ------------------------------------------------------------------ brand filter

    def test_brand_filter(self):
        response = self.client.get(self.products_url, {"brand": "urban-loom"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            sorted(self.names(response)),
            ["Ceramic Vase", "Cotton Jacket", "Linen Shirt"],
        )

    def test_unknown_or_inactive_brand_returns_404(self):
        self.assertEqual(
            self.client.get(self.products_url, {"brand": "nope"}).status_code, 404
        )
        self.assertEqual(
            self.client.get(self.products_url, {"brand": "retired"}).status_code, 404
        )

    # ------------------------------------------------------------------ visibility

    def test_hidden_draft_and_variantless_products_are_not_listed(self):
        everything = set(self.names(self.client.get(self.products_url, {"page_size": 100})))
        for hidden in ("Draft Shirt", "Hidden Shirt", "Nested Hidden Shirt", "Variantless Shirt"):
            self.assertNotIn(hidden, everything)

    # ------------------------------------------------------------------ combined filters

    def test_search_and_brand(self):
        response = self.client.get(
            self.products_url, {"search": "shirt", "brand": "urban-loom"}
        )
        self.assertEqual(self.names(response), ["Linen Shirt"])

    def test_search_category_and_price_range(self):
        response = self.client.get(
            self.products_url,
            {"search": "shirt", "category": "fashion", "min_price": "1000"},
        )
        self.assertEqual(self.names(response), ["Denim Shirt"])

    def test_brand_category_price_and_sort_together(self):
        response = self.client.get(
            self.products_url,
            {
                "brand": "urban-loom",
                "category": "fashion",
                "min_price": "500",
                "max_price": "3000",
                "sort": "price_desc",
            },
        )
        self.assertEqual(self.names(response), ["Cotton Jacket", "Linen Shirt"])

        ascending = self.client.get(
            self.products_url,
            {"brand": "urban-loom", "category": "fashion", "sort": "price_asc"},
        )
        self.assertEqual(self.names(ascending), ["Linen Shirt", "Cotton Jacket"])

    def test_category_filter_includes_descendants(self):
        response = self.client.get(self.products_url, {"category": "fashion", "page_size": 100})
        self.assertEqual(
            sorted(self.names(response)),
            ["Cotton Jacket", "Denim Shirt", "Linen Shirt", "Retired Brand Tee"],
        )

    def test_filters_with_no_match_return_empty_results(self):
        response = self.client.get(
            self.products_url,
            {"search": "shirt", "brand": "northstar", "max_price": "100"},
        )
        body = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["count"], 0)
        self.assertEqual(body["results"], [])
        self.assertEqual(body["total_pages"], 0)

    def test_relevance_sort_with_other_filters(self):
        response = self.client.get(
            self.products_url,
            {"search": "shirt", "category": "fashion", "sort": "relevance"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(self.names(response)), {"Linen Shirt", "Denim Shirt"})

    # ------------------------------------------------------------------ pagination

    def test_pagination_metadata_and_boundaries(self):
        first = self.client.get(
            self.products_url, {"category": "fashion", "page_size": 2, "sort": "price_asc"}
        ).json()
        self.assertEqual(first["count"], 4)
        self.assertEqual(first["total_pages"], 2)
        self.assertEqual(first["page"], 1)
        self.assertEqual(first["next"], 2)
        self.assertIsNone(first["previous"])
        self.assertEqual(len(first["results"]), 2)

        last = self.client.get(
            self.products_url,
            {"category": "fashion", "page_size": 2, "page": 2, "sort": "price_asc"},
        ).json()
        self.assertIsNone(last["next"])
        self.assertEqual(last["previous"], 1)
        self.assertEqual(len(last["results"]), 2)

        names = [p["name"] for p in first["results"]] + [p["name"] for p in last["results"]]
        self.assertEqual(len(set(names)), 4, "pages must not repeat products")

    def test_page_past_the_end_returns_empty_results(self):
        body = self.client.get(
            self.products_url, {"category": "fashion", "page_size": 2, "page": 9}
        ).json()
        self.assertEqual(body["results"], [])
        self.assertEqual(body["count"], 4)
        self.assertIsNone(body["next"])

    def test_invalid_pagination_values_are_rejected(self):
        for params in (
            {"page": "0"},
            {"page": "abc"},
            {"page_size": "0"},
            {"page_size": "101"},
        ):
            with self.subTest(params=params):
                self.assertEqual(
                    self.client.get(self.products_url, params).status_code, 400
                )

    def test_invalid_sort_and_price_values_are_rejected(self):
        for params in (
            {"sort": "bogus"},
            {"min_price": "-1"},
            {"max_price": "abc"},
            {"min_price": "500", "max_price": "100"},
        ):
            with self.subTest(params=params):
                self.assertEqual(
                    self.client.get(self.products_url, params).status_code, 400
                )

    # ------------------------------------------------------------------ category APIs

    def test_category_tree_hides_inactive_branches(self):
        slugs = [node["slug"] for node in self.client.get(reverse("catalog:category-tree")).json()]
        self.assertIn("fashion", slugs)
        self.assertNotIn("hidden", slugs)
        self.assertNotIn("under-hidden", slugs)

    def test_category_product_count_matches_product_list_count(self):
        tree = {n["slug"]: n for n in self.client.get(reverse("catalog:category-tree")).json()}
        listed = self.client.get(self.products_url, {"category": "fashion"}).json()["count"]
        self.assertEqual(tree["fashion"]["product_count"], listed)
        self.assertEqual(tree["fashion"]["product_count"], 4)

    def test_category_detail_has_breadcrumbs_and_children(self):
        shirts = self.client.get(reverse("catalog:category-detail", args=["shirts"])).json()
        self.assertEqual([c["slug"] for c in shirts["breadcrumbs"]], ["fashion"])

        fashion = self.client.get(reverse("catalog:category-detail", args=["fashion"])).json()
        self.assertEqual(fashion["breadcrumbs"], [])
        self.assertEqual([c["slug"] for c in fashion["children"]], ["shirts"])

    def test_inactive_or_unknown_category_detail_is_404(self):
        for slug in ("hidden", "under-hidden", "missing"):
            with self.subTest(slug=slug):
                self.assertEqual(
                    self.client.get(reverse("catalog:category-detail", args=[slug])).status_code,
                    404,
                )

    def test_product_in_inactive_category_detail_is_404(self):
        self.assertEqual(
            self.client.get(reverse("catalog:product-detail", args=["hidden-shirt"])).status_code,
            404,
        )


class SellerVariantAndArchiveAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name="Variant Cat", slug="variant-cat")

        cls.owner = User.objects.create_user(
            email="variant-owner@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )
        cls.seller = Seller.objects.create(
            owner_user=cls.owner,
            business_name="Variant Seller",
            display_name="Variant Seller",
            slug="variant-seller",
            status=Seller.Status.ACTIVE,
        )
        SellerMember.objects.create(
            seller=cls.seller, user=cls.owner, member_role=SellerMember.MemberRole.OWNER
        )

        cls.outsider = User.objects.create_user(
            email="variant-outsider@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )
        cls.other_owner = User.objects.create_user(
            email="variant-other-owner@example.com",
            password="StrongPassword123!",
            role=User.Role.SELLER,
        )
        cls.other_seller = Seller.objects.create(
            owner_user=cls.other_owner,
            business_name="Other Seller",
            display_name="Other Seller",
            slug="other-variant-seller",
            status=Seller.Status.ACTIVE,
        )
        SellerMember.objects.create(
            seller=cls.other_seller,
            user=cls.other_owner,
            member_role=SellerMember.MemberRole.OWNER,
        )

        cls.product = make_product(
            cls.seller, cls.category, None, "Seller Item", "seller-item", "500.00"
        )
        cls.default_variant = cls.product.variants.get()

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.owner)
        self.list_url = reverse(
            "catalog:seller-product-variant-list-create",
            kwargs={"seller_id": self.seller.pk, "public_id": self.product.public_id},
        )

    def payload(self, **overrides):
        data = {
            "sku": "NEW-SKU-1",
            "name": "Large",
            "mrp": "700.00",
            "selling_price": "600.00",
            "is_default": False,
            "is_active": True,
        }
        data.update(overrides)
        return data

    def detail_url(self, variant, seller=None, product=None):
        return reverse(
            "catalog:seller-product-variant-detail",
            kwargs={
                "seller_id": (seller or self.seller).pk,
                "public_id": (product or self.product).public_id,
                "variant_public_id": variant.public_id,
            },
        )

    def test_owner_can_create_and_list_variants(self):
        created = self.client.post(self.list_url, self.payload(), format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["sku"], "NEW-SKU-1")

        listed = self.client.get(self.list_url)
        self.assertEqual(listed.status_code, 200)
        skus = {item["sku"] for item in listed.json()}
        self.assertIn("NEW-SKU-1", skus)
        self.assertIn(self.default_variant.sku, skus)

    def test_duplicate_sku_is_rejected(self):
        response = self.client.post(
            self.list_url, self.payload(sku=self.default_variant.sku), format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_selling_price_cannot_exceed_mrp(self):
        response = self.client.post(
            self.list_url, self.payload(mrp="100.00", selling_price="200.00"), format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_new_default_variant_replaces_previous_default(self):
        response = self.client.post(
            self.list_url, self.payload(is_default=True), format="json"
        )
        self.assertEqual(response.status_code, 201)

        self.default_variant.refresh_from_db()
        self.assertFalse(self.default_variant.is_default)
        self.assertEqual(
            ProductVariant.objects.filter(product=self.product, is_default=True).count(), 1
        )

    def test_variant_can_be_updated(self):
        response = self.client.patch(
            self.detail_url(self.default_variant),
            {"selling_price": "450.00"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.default_variant.refresh_from_db()
        self.assertEqual(self.default_variant.selling_price, Decimal("450.00"))

    def test_variant_update_cannot_break_price_rule(self):
        response = self.client.patch(
            self.detail_url(self.default_variant),
            {"selling_price": "9999.00"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_client_cannot_supply_protected_variant_fields(self):
        response = self.client.post(
            self.list_url,
            self.payload(product=self.product.pk, public_id="11111111-1111-1111-1111-111111111111"),
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_deleted_variant_disappears_from_public_detail(self):
        extra = ProductVariant.objects.create(
            product=self.product,
            sku="EXTRA-1",
            name="Extra",
            mrp=Decimal("900.00"),
            selling_price=Decimal("800.00"),
        )
        public_url = reverse("catalog:product-detail", args=[self.product.slug])

        before = {v["public_id"] for v in self.client.get(public_url).json()["variants"]}
        self.assertIn(str(extra.public_id), before)

        self.assertEqual(self.client.delete(self.detail_url(extra)).status_code, 204)

        after = {v["public_id"] for v in self.client.get(public_url).json()["variants"]}
        self.assertNotIn(str(extra.public_id), after)

    def test_non_member_cannot_manage_variants(self):
        self.client.force_authenticate(user=self.outsider)
        self.assertEqual(self.client.get(self.list_url).status_code, 403)
        self.assertEqual(
            self.client.post(self.list_url, self.payload(), format="json").status_code, 403
        )

    def test_unauthenticated_user_cannot_manage_variants(self):
        self.client.force_authenticate(user=None)
        self.assertIn(self.client.get(self.list_url).status_code, (401, 403))

    def test_seller_cannot_reach_another_sellers_product(self):
        self.client.force_authenticate(user=self.other_owner)
        url = reverse(
            "catalog:seller-product-variant-list-create",
            kwargs={"seller_id": self.other_seller.pk, "public_id": self.product.public_id},
        )
        self.assertEqual(self.client.get(url).status_code, 404)

    # ------------------------------------------------------------------ archiving

    def test_archiving_a_product_hides_it_everywhere_public(self):
        url = reverse(
            "catalog:seller-product-detail",
            kwargs={"seller_id": self.seller.pk, "public_id": self.product.public_id},
        )
        self.assertEqual(self.client.delete(url).status_code, 204)

        self.product.refresh_from_db()
        self.assertEqual(self.product.status, Product.Status.ARCHIVED)
        self.assertIsNotNone(self.product.deleted_at)

        anonymous = APIClient()
        self.assertEqual(
            anonymous.get(reverse("catalog:product-detail", args=[self.product.slug])).status_code,
            404,
        )
        listed = anonymous.get(reverse("catalog:product-list"), {"search": "Seller Item"}).json()
        self.assertEqual(listed["count"], 0)

        seller_list = self.client.get(
            reverse("catalog:seller-product-list-create", kwargs={"seller_id": self.seller.pk})
        ).json()
        rows = seller_list["results"] if isinstance(seller_list, dict) else seller_list
        self.assertNotIn(str(self.product.public_id), [row["public_id"] for row in rows])
