"""Module 2 catalog models. Table/column names mirror slicko_schema.sql exactly."""

import uuid
from decimal import Decimal

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models, transaction
from django.db.models import F, Q
from django.db.models.expressions import RawSQL
from django.utils.text import slugify

MAX_CATEGORY_DEPTH = 5


class Category(models.Model):
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.RESTRICT, related_name="children")
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=180, unique=True)
    path = models.TextField(blank=True, default="")
    depth = models.SmallIntegerField(default=0)
    description = models.TextField(null=True, blank=True)
    image_url = models.TextField(null=True, blank=True)
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "categories"
        ordering = ("sort_order", "name")
        indexes = [
            models.Index(fields=["parent"], name="idx_categories_parent"),
            models.Index(fields=["path"], opclasses=["text_pattern_ops"], name="idx_categories_path"),
        ]

    def _unique_slug(self):
        base = slugify(self.slug or self.name)[:170] or "category"
        candidate, suffix = base, 2
        qs = type(self).objects.exclude(pk=self.pk)
        while qs.filter(slug=candidate).exists():
            candidate = f"{base[:170-len(str(suffix))-1]}-{suffix}"
            suffix += 1
        return candidate

    def save(self, *args, **kwargs):
        with transaction.atomic():
            old_path = None
            if self.pk:
                old_path = type(self).objects.select_for_update().filter(pk=self.pk).values_list("path", flat=True).first()
            self.slug = self._unique_slug()
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"slug", "path", "depth", "updated_at"}
            if self.parent_id:
                parent = type(self).objects.select_for_update().get(pk=self.parent_id)
                if self.pk and (parent.pk == self.pk or parent.path.startswith(old_path or "\0")):
                    raise ValueError("A category cannot be moved under itself or one of its descendants.")
                self.depth = parent.depth + 1
                if self.depth >= MAX_CATEGORY_DEPTH:
                    raise ValueError(f"Category depth cannot exceed {MAX_CATEGORY_DEPTH} levels.")
                self.path = f"{parent.path}{self.pk or '0'}/"
            else:
                self.depth = 0
                self.path = f"/{self.pk or '0'}/"
            super().save(*args, **kwargs)
            # Replace the temporary zero with the newly assigned PK, then propagate to descendants.
            if self.path.endswith("/0/"):
                self.path = self.path[:-2] + f"{self.pk}/"
                type(self).objects.filter(pk=self.pk).update(path=self.path, depth=self.depth)
            if old_path and old_path != self.path:
                descendants = type(self).objects.select_for_update().filter(path__startswith=old_path).exclude(pk=self.pk)
                for child in descendants.order_by("depth", "pk"):
                    suffix = child.path[len(old_path):]
                    child.path = self.path + suffix
                    child.depth = self.depth + suffix.count("/")
                    if child.depth >= MAX_CATEGORY_DEPTH:
                        raise ValueError(f"Moving this category would exceed {MAX_CATEGORY_DEPTH} levels.")
                    type(self).objects.filter(pk=child.pk).update(path=child.path, depth=child.depth)

    def __str__(self):
        return self.name


class Brand(models.Model):
    name = models.CharField(max_length=150, unique=True)
    slug = models.SlugField(max_length=180, unique=True)
    logo_url = models.TextField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "brands"
        ordering = ("name",)

    def __str__(self):
        return self.name


class GSTHSNCode(models.Model):
    code = models.CharField(max_length=8, primary_key=True)
    description = models.TextField()
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "gst_hsn_codes"

    def __str__(self):
        return self.code


class GSTRateRule(models.Model):
    hsn_code = models.ForeignKey(GSTHSNCode, on_delete=models.DO_NOTHING, db_column="hsn_code", related_name="rate_rules")
    min_unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    max_unit_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2)
    cess_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "gst_rate_rules"
        indexes = [models.Index(fields=["hsn_code", "effective_from"], name="idx_gst_rules_lookup")]
        constraints = [
            models.CheckConstraint(condition=Q(gst_rate__gte=0), name="gst_rate_nonnegative"),
            models.CheckConstraint(condition=Q(max_unit_price__isnull=True) | Q(max_unit_price__gt=F("min_unit_price")), name="gst_rate_price_range"),
        ]


class Product(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        ARCHIVED = "archived", "Archived"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    seller = models.ForeignKey("accounts.Seller", on_delete=models.PROTECT, related_name="catalog_products")
    category = models.ForeignKey(Category, on_delete=models.RESTRICT, related_name="products")
    brand = models.ForeignKey(Brand, null=True, blank=True, on_delete=models.SET_NULL, related_name="products")
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=280, unique=True)
    short_description = models.CharField(max_length=500, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    specifications = models.JSONField(default=dict)
    hsn_code = models.ForeignKey(GSTHSNCode, null=True, blank=True, on_delete=models.DO_NOTHING, db_column="hsn_code")
    status = models.TextField(choices=Status.choices, default=Status.DRAFT)
    is_returnable = models.BooleanField(default=True)
    return_window_days = models.SmallIntegerField(default=7)
    is_cod_available = models.BooleanField(default=True)
    avg_rating = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal("0.00"))
    rating_count = models.IntegerField(default=0)
    sales_count = models.IntegerField(default=0)
    search_vector = models.GeneratedField(
        expression=RawSQL("setweight(to_tsvector('english', coalesce(name, '')), 'A') || setweight(to_tsvector('english', coalesce(short_description, '')), 'B')", [], output_field=SearchVectorField()),
        output_field=SearchVectorField(), db_persist=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "products"
        indexes = [
            models.Index(fields=["category"], name="idx_products_category", condition=Q(deleted_at__isnull=True, status="active")),
            models.Index(fields=["brand"], name="idx_products_brand", condition=Q(deleted_at__isnull=True)),
            models.Index(fields=["seller"], name="idx_products_seller", condition=Q(deleted_at__isnull=True)),
            GinIndex(fields=["search_vector"], name="idx_products_search"),
            GinIndex(fields=["name"], opclasses=["gin_trgm_ops"], name="idx_products_name_trgm"),
            models.Index(fields=["-sales_count", "-avg_rating"], name="idx_products_popularity"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(status__in=["draft", "active", "inactive", "archived"]), name="products_status_check"),
            models.CheckConstraint(condition=Q(return_window_days__gte=0), name="products_return_window_check"),
        ]

    def __str__(self):
        return self.name


class Attribute(models.Model):
    class DisplayType(models.TextChoices):
        TEXT = "text", "Text"
        COLOR_SWATCH = "color_swatch", "Color swatch"
        IMAGE = "image", "Image"

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    display_type = models.TextField(choices=DisplayType.choices, default=DisplayType.TEXT)
    is_filterable = models.BooleanField(default=True)

    class Meta:
        db_table = "attributes"
        ordering = ("name",)


class AttributeValue(models.Model):
    attribute = models.ForeignKey(Attribute, on_delete=models.CASCADE, related_name="values")
    value = models.CharField(max_length=150)
    slug = models.SlugField(max_length=180)
    color_hex = models.CharField(max_length=7, null=True, blank=True)
    sort_order = models.IntegerField(default=0)

    class Meta:
        db_table = "attribute_values"
        ordering = ("sort_order", "value")
        constraints = [models.UniqueConstraint(fields=["attribute", "slug"], name="uq_attribute_value_slug")]

    def __str__(self):
        return f"{self.attribute.name}: {self.value}"


class ProductVariant(models.Model):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    sku = models.CharField(max_length=64, unique=True)
    barcode = models.CharField(max_length=64, null=True, blank=True)
    name = models.CharField(max_length=255, null=True, blank=True)
    mrp = models.DecimalField(max_digits=12, decimal_places=2)
    selling_price = models.DecimalField(max_digits=12, decimal_places=2)
    cost_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    weight_grams = models.IntegerField(null=True, blank=True)
    length_mm = models.IntegerField(null=True, blank=True)
    width_mm = models.IntegerField(null=True, blank=True)
    height_mm = models.IntegerField(null=True, blank=True)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    attribute_values = models.ManyToManyField(AttributeValue, through="VariantAttributeValue", related_name="variants")

    class Meta:
        db_table = "product_variants"
        indexes = [
            models.Index(fields=["product"], condition=Q(deleted_at__isnull=True), name="idx_variants_product"),
            models.Index(fields=["selling_price"], condition=Q(deleted_at__isnull=True, is_active=True), name="idx_variants_price"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(mrp__gte=0), name="variant_mrp_nonnegative"),
            models.CheckConstraint(condition=Q(selling_price__gte=0), name="variant_selling_nonnegative"),
            models.CheckConstraint(condition=Q(cost_price__isnull=True) | Q(cost_price__gte=0), name="variant_cost_nonnegative"),
            models.CheckConstraint(condition=Q(weight_grams__isnull=True) | Q(weight_grams__gte=0), name="variant_weight_nonnegative"),
            models.CheckConstraint(condition=Q(selling_price__lte=F("mrp")), name="variant_price_le_mrp"),
            models.UniqueConstraint(fields=["product"], condition=Q(is_default=True, deleted_at__isnull=True), name="uq_variants_one_default"),
        ]

    def __str__(self):
        return self.sku


class VariantAttributeValue(models.Model):
    pk = models.CompositePrimaryKey("variant", "attribute_value")
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, db_column="variant_id")
    attribute_value = models.ForeignKey(AttributeValue, on_delete=models.RESTRICT, db_column="attribute_value_id")

    class Meta:
        db_table = "variant_attribute_values"
        indexes = [models.Index(fields=["attribute_value"], name="idx_vav_value")]


class ProductMedia(models.Model):
    class MediaType(models.TextChoices):
        IMAGE = "image", "Image"
        VIDEO = "video", "Video"

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="media")
    variant = models.ForeignKey(ProductVariant, null=True, blank=True, on_delete=models.CASCADE, related_name="media")
    media_type = models.TextField(choices=MediaType.choices, default=MediaType.IMAGE)
    url = models.TextField()
    thumbnail_url = models.TextField(null=True, blank=True)
    alt_text = models.CharField(max_length=255, null=True, blank=True)
    sort_order = models.IntegerField(default=0)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "product_media"
        indexes = [models.Index(fields=["product", "sort_order"], name="idx_media_product")]
        constraints = [models.CheckConstraint(condition=Q(media_type__in=["image", "video"]), name="product_media_type_check")]


class Inventory(models.Model):
    variant = models.OneToOneField(ProductVariant, primary_key=True, on_delete=models.CASCADE, db_column="variant_id", related_name="inventory")
    quantity_on_hand = models.IntegerField(default=0)
    quantity_reserved = models.IntegerField(default=0)
    low_stock_threshold = models.IntegerField(default=5)
    allow_backorder = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "inventory"
        constraints = [
            models.CheckConstraint(condition=Q(quantity_on_hand__gte=0), name="inventory_onhand_nonnegative"),
            models.CheckConstraint(condition=Q(quantity_reserved__gte=0), name="inventory_reserved_nonnegative"),
            models.CheckConstraint(condition=Q(low_stock_threshold__gte=0), name="inventory_threshold_nonnegative"),
            models.CheckConstraint(condition=Q(allow_backorder=True) | Q(quantity_reserved__lte=F("quantity_on_hand")), name="inventory_reserved_le_onhand"),
        ]


class InventoryMovement(models.Model):
    class Reason(models.TextChoices):
        PURCHASE = "purchase", "Purchase"
        SALE = "sale", "Sale"
        CANCELLATION_RESTOCK = "cancellation_restock", "Cancellation restock"
        RETURN_RESTOCK = "return_restock", "Return restock"
        RETURN_NO_RESTOCK = "return_no_restock", "Return without restock"
        MANUAL_ADJUSTMENT = "manual_adjustment", "Manual adjustment"
        DAMAGE = "damage", "Damage"
        CORRECTION = "correction", "Correction"
        INITIAL = "initial", "Initial"

    variant = models.ForeignKey(ProductVariant, on_delete=models.RESTRICT, related_name="inventory_movements")
    change_qty = models.IntegerField()
    on_hand_after = models.IntegerField()
    reason = models.TextField(choices=Reason.choices)
    reference_type = models.CharField(max_length=30, null=True, blank=True)
    reference_id = models.BigIntegerField(null=True, blank=True)
    note = models.TextField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="catalog_inventory_movements")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "inventory_movements"
        indexes = [models.Index(fields=["variant", "-created_at"], name="idx_inv_mov_variant")]
        constraints = [
            models.CheckConstraint(condition=~Q(change_qty=0), name="inventory_movement_nonzero"),
            models.CheckConstraint(condition=Q(reason__in=["purchase", "sale", "cancellation_restock", "return_restock", "return_no_restock", "manual_adjustment", "damage", "correction", "initial"]), name="inventory_movement_reason_check"),
        ]


class Review(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PUBLISHED = "published", "Published"
        REJECTED = "rejected", "Rejected"

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="catalog_reviews")
    order_item_id = models.BigIntegerField(null=True, blank=True)
    rating = models.SmallIntegerField()
    title = models.CharField(max_length=200, null=True, blank=True)
    body = models.TextField(null=True, blank=True)
    is_verified_purchase = models.BooleanField(default=False)
    status = models.TextField(choices=Status.choices, default=Status.PUBLISHED)
    helpful_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "reviews"
        indexes = [models.Index(fields=["product", "-created_at"], condition=Q(status="published"), name="idx_reviews_product")]
        constraints = [
            models.UniqueConstraint(fields=["product", "user"], name="uq_review_product_user"),
            models.CheckConstraint(condition=Q(rating__gte=1, rating__lte=5), name="reviews_rating_check"),
            models.CheckConstraint(condition=Q(status__in=["pending", "published", "rejected"]), name="reviews_status_check"),
        ]


class ReviewMedia(models.Model):
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="media")
    url = models.TextField()

    class Meta:
        db_table = "review_media"


class SearchQuery(models.Model):
    class Platform(models.TextChoices):
        WEB = "web", "Web"
        ANDROID = "android", "Android"
        IOS = "ios", "iOS"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="catalog_search_queries")
    session_key = models.CharField(max_length=64, null=True, blank=True)
    query_text = models.CharField(max_length=255)
    filters = models.JSONField(null=True, blank=True)
    result_count = models.IntegerField(default=0)
    platform = models.TextField(choices=Platform.choices, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "search_queries"
        indexes = [models.Index(fields=["query_text", "-created_at"], name="idx_search_queries_text")]
        constraints = [
            models.CheckConstraint(condition=Q(platform__isnull=True) | Q(platform__in=["web", "android", "ios"]), name="search_queries_platform_check"),
        ]
