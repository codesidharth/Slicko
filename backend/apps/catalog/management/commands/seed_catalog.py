from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Seller, User
from apps.catalog.models import (
    Attribute, AttributeValue, Brand, Category, Inventory, Product,
    ProductMedia, ProductVariant, Review, ReviewMedia, VariantAttributeValue,
)
from apps.catalog.services import recalculate_product_rating


CATEGORY_DATA = {
    "fashion": ("Fashion", ["Men", "Women", "Accessories"]),
    "footwear": ("Footwear", ["Men's Shoes", "Women's Shoes", "Sports Shoes"]),
    "home": ("Home & Living", ["Furniture", "Kitchen", "Decor"]),
    "tech": ("Electronics", ["Mobiles", "Computers", "Audio"]),
    "beauty": ("Beauty", ["Skincare", "Makeup", "Haircare"]),
    "kids": ("Kids", ["Clothing", "Toys", "Baby Care"]),
}
BRANDS = ["Northstar", "Urban Loom", "NovaTech", "Casa Living", "Glow Lab", "PlayNest"]


class Command(BaseCommand):
    help = "Create deterministic demo catalog data for local development."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing catalog demo data before seeding.")
        parser.add_argument("--force", action="store_true", help="Allow seeding when DEBUG is False.")

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError("seed_catalog is disabled unless DEBUG=True or --force is supplied.")
        if options["reset"]:
            self._reset()
        seller = Seller.objects.get(slug="slicko", is_platform_owned=True)
        categories = self._categories()
        brands = self._brands()
        attrs = self._attributes()
        products = []
        for index in range(40):
            top_slug = list(CATEGORY_DATA)[index % len(CATEGORY_DATA)]
            category = categories[f"{top_slug}-child-{index % 3 + 1}"]
            if index == 39:
                category = categories["inactive-demo-category"]
            status = "active"
            if index in (35, 36):
                status = "draft"
            elif index == 37:
                status = "archived"
            elif index == 38:
                status = "inactive"
            slug = f"demo-product-{index + 1:02d}"
            product, _ = Product.objects.update_or_create(
                slug=slug,
                defaults={
                    "seller": seller,
                    "category": category,
                    "brand": brands[index % len(brands)],
                    "name": f"Demo Product {index + 1:02d}",
                    "short_description": "A sample SLICKO catalog product for local testing.",
                    "description": "Demo catalog item. Replace this content with real product copy.",
                    "specifications": {"Material": "Premium", "Warranty": "1 year"},
                    "status": status,
                    "is_returnable": True,
                    "return_window_days": 7,
                    "is_cod_available": index % 4 != 0,
                    "sales_count": index * 3,
                    "deleted_at": timezone.now() if index == 34 else None,
                },
            )
            products.append(product)
            variant_count = 2 if index == 32 else 1 + (index % 8)
            for variant_index in range(variant_count):
                sku = f"SLK-DEMO-{index + 1:02d}-{variant_index + 1:02d}"
                price = Decimal(499 + index * 100 + variant_index * 50).quantize(Decimal("0.01"))
                variant, _ = ProductVariant.objects.update_or_create(
                    sku=sku,
                    defaults={
                        "product": product,
                        "name": f"Variant {variant_index + 1}",
                        "mrp": price + Decimal("200.00"),
                        "selling_price": price,
                        "is_default": variant_index == 0,
                        "is_active": index != 33,
                        "deleted_at": timezone.now() if index == 32 and variant_index == 1 else None,
                    },
                )
                color = attrs["color"][variant_index % len(attrs["color"])]
                size = attrs["size"][variant_index % len(attrs["size"])]
                VariantAttributeValue.objects.get_or_create(variant=variant, attribute_value=color)
                VariantAttributeValue.objects.get_or_create(variant=variant, attribute_value=size)
                edition = attrs["edition"][variant_index % len(attrs["edition"])]
                VariantAttributeValue.objects.get_or_create(variant=variant, attribute_value=edition)
                if variant_index == 0:
                    ProductMedia.objects.get_or_create(
                        product=product, variant=None, url=f"/images/cat-{top_slug}.jpg",
                        defaults={"alt_text": product.name, "is_primary": True, "sort_order": 0},
                    )
                if variant_index == 1:
                    ProductMedia.objects.get_or_create(
                        product=product, variant=variant, url=f"/images/cat-{top_slug}.jpg",
                        defaults={"alt_text": f"{product.name} color variant", "sort_order": 1},
                    )
                on_hand, reserved, backorder = self._stock_case(index, variant_index)
                Inventory.objects.update_or_create(
                    variant=variant,
                    defaults={"quantity_on_hand": on_hand, "quantity_reserved": reserved,
                              "low_stock_threshold": 5, "allow_backorder": backorder},
                )
        self._reviews(products)
        for product in products:
            recalculate_product_rating(product.pk)
        self.stdout.write(self.style.SUCCESS("Catalog demo data seeded successfully (40 products, up to 8 variants each, 60 reviews)."))

    def _categories(self):
        result = {}
        for slug, (name, children) in CATEGORY_DATA.items():
            root, _ = Category.objects.update_or_create(slug=slug, defaults={"name": name, "parent": None, "is_active": True, "image_url": f"/images/cat-{slug}.jpg"})
            result[slug] = root
            for idx, child_name in enumerate(children, 1):
                child_slug = f"{slug}-{idx}"
                child, _ = Category.objects.update_or_create(slug=child_slug, defaults={"name": child_name, "parent": root, "is_active": True})
                result[f"{slug}-child-{idx}"] = child
                if slug == "fashion" and idx == 1:
                    grandchild, _ = Category.objects.update_or_create(slug="fashion-men-shirts", defaults={"name": "Shirts", "parent": child, "is_active": True})
                    result["fashion-grandchild"] = grandchild
        inactive, _ = Category.objects.update_or_create(slug="inactive-demo-category", defaults={"name": "Inactive Demo Category", "parent": result["fashion"], "is_active": False})
        result["inactive-demo-category"] = inactive
        return result

    def _brands(self):
        return [Brand.objects.update_or_create(slug=name.lower().replace(" ", "-"), defaults={"name": name, "is_active": True})[0] for name in BRANDS]

    def _attributes(self):
        size, _ = Attribute.objects.update_or_create(slug="size", defaults={"name": "Size", "display_type": "text", "is_filterable": True})
        color, _ = Attribute.objects.update_or_create(slug="color", defaults={"name": "Color", "display_type": "color_swatch", "is_filterable": True})
        edition, _ = Attribute.objects.update_or_create(slug="edition", defaults={"name": "Edition", "display_type": "text", "is_filterable": True})
        def values(attribute, data):
            return [AttributeValue.objects.update_or_create(attribute=attribute, slug=slug, defaults={"value": label, "color_hex": hex_code, "sort_order": order})[0] for order, (slug, label, hex_code) in enumerate(data)]
        return {
            "size": values(size, [("s", "S", None), ("m", "M", None), ("l", "L", None), ("xl", "XL", None)]),
            "color": values(color, [("black", "Black", "#111111"), ("blue", "Blue", "#2563EB"), ("white", "White", "#FFFFFF"), ("green", "Green", "#16A34A")]),
            "edition": values(edition, [("standard", "Standard", None), ("premium", "Premium", None)]),
        }

    @staticmethod
    def _stock_case(product_index, variant_index):
        case = (product_index + variant_index) % 4
        if case == 0:
            return 25, 2, False
        if case == 1:
            return 3, 0, False
        if case == 2:
            return 0, 0, False
        return 0, 0, True

    def _reviews(self, products):
        for index in range(60):
            email = f"demo-reviewer-{index + 1}@example.com"
            user, created = User.objects.get_or_create(email=email, defaults={"role": "customer", "first_name": f"Demo{index + 1}", "last_name": "Reviewer"})
            if created:
                user.set_unusable_password()
                user.save(update_fields=["password"])
            product = products[index % 30]
            rating = (index % 5) + 1
            status = ("published", "pending", "rejected")[index % 3]
            Review.objects.update_or_create(product=product, user=user, defaults={"rating": rating, "title": "Demo review", "body": "A sample review for testing the catalog.", "status": status, "is_verified_purchase": index % 2 == 0})

    def _reset(self):
        ReviewMedia.objects.all().delete()
        Review.objects.all().delete()
        ProductMedia.objects.all().delete()
        Inventory.objects.all().delete()
        VariantAttributeValue.objects.all().delete()
        ProductVariant.objects.all().delete()
        Product.objects.all().delete()
        AttributeValue.objects.all().delete()
        Attribute.objects.all().delete()
        Brand.objects.all().delete()
        Category.objects.all().delete()
        User.objects.filter(email__startswith="demo-reviewer-").delete()
