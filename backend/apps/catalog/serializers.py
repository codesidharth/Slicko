
from rest_framework import serializers

from .models import (
    AttributeValue,
    Brand,
    Category,
    Product,
    ProductVariant,
    ProductMedia,
    Review,
    Inventory,
    InventoryMovement,
)
from .services import inventory_availability


def _variant_stock_data(variant):
    inventory = getattr(variant, "inventory", None)

    if not inventory:
        return {
            "available_quantity": 0,
            "is_in_stock": False,
            "is_orderable": False,
        }

    available_quantity, _, _ = inventory_availability(inventory)

    is_in_stock = available_quantity > 0
    is_orderable = is_in_stock or bool(inventory.allow_backorder)

    return {
        "available_quantity": available_quantity,
        "is_in_stock": is_in_stock,
        "is_orderable": is_orderable,
    }


class CategoryAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = (
            "id",
            "name",
            "slug",
            "parent",
            "description",
            "image_url",
            "sort_order",
            "is_active",
            "depth",
            "path",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "depth",
            "path",
            "created_at",
            "updated_at",
        )
        extra_kwargs = {
            "slug": {
                "required": False,
                "allow_blank": True,
            }
        }

    def validate_parent(self, parent):
        instance = self.instance

        if instance and parent:
            if parent.pk == instance.pk:
                raise serializers.ValidationError(
                    "A category cannot be its own parent."
                )

            if instance.path and parent.path.startswith(instance.path):
                raise serializers.ValidationError(
                    "A category cannot be moved under itself or one of its descendants."
                )

        return parent


class ProductListSerializer(serializers.ModelSerializer):
    category = serializers.SerializerMethodField()
    brand = serializers.SerializerMethodField()
    variant = serializers.SerializerMethodField()
    images = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            "public_id",
            "name",
            "slug",
            "short_description",
            "category",
            "brand",
            "variant",
            "images",
            "avg_rating",
            "rating_count",
            "is_returnable",
            "return_window_days",
            "is_cod_available",
        )

    def get_category(self, obj):
        return {
            "id": obj.category_id,
            "name": obj.category.name,
            "slug": obj.category.slug,
        }

    def get_brand(self, obj):
        if not obj.brand or not obj.brand.is_active:
            return None

        return {
            "name": obj.brand.name,
            "slug": obj.brand.slug,
            "logo_url": obj.brand.logo_url,
        }

    def get_variant(self, obj):
        variants = getattr(obj, "public_variants", None)

        if variants is None:
            variants = list(
                obj.variants.filter(
                    is_active=True,
                    deleted_at__isnull=True,
                )
                .select_related("inventory")
                .order_by("-is_default", "selling_price", "id")
            )

        if not variants:
            return None

        variant = variants[0]
        stock = _variant_stock_data(variant)

        return {
            "public_id": str(variant.public_id),
            "name": variant.name,
            "selling_price": variant.selling_price,
            "mrp": variant.mrp,
            **stock,
        }

    def get_images(self, obj):
        media_items = getattr(obj, "public_media", None)

        if media_items is None:
            media_items = obj.media.filter(
                media_type=ProductMedia.MediaType.IMAGE
            ).order_by("-is_primary", "sort_order", "id")

        return [
            {
                "url": media.url,
                "thumbnail_url": media.thumbnail_url,
                "alt_text": media.alt_text,
                "is_primary": media.is_primary,
            }
            for media in media_items
        ]


class ProductVariantDetailSerializer(serializers.ModelSerializer):
    attributes = serializers.SerializerMethodField()
    available_quantity = serializers.SerializerMethodField()
    is_in_stock = serializers.SerializerMethodField()
    is_orderable = serializers.SerializerMethodField()

    class Meta:
        model = ProductVariant
        fields = (
            "public_id",
            "name",
            "mrp",
            "selling_price",
            "weight_grams",
            "length_mm",
            "width_mm",
            "height_mm",
            "is_default",
            "available_quantity",
            "is_in_stock",
            "is_orderable",
            "attributes",
        )

    def _stock_info(self, obj):
        if not hasattr(obj, "_cached_stock"):
            obj._cached_stock = _variant_stock_data(obj)

        return obj._cached_stock

    def get_available_quantity(self, obj):
        return self._stock_info(obj)["available_quantity"]

    def get_is_in_stock(self, obj):
        return self._stock_info(obj)["is_in_stock"]

    def get_is_orderable(self, obj):
        return self._stock_info(obj)["is_orderable"]

    def get_attributes(self, obj):
        values = getattr(
            obj,
            "public_attribute_values",
            obj.attribute_values.all(),
        )

        return [
            {
                "name": value.attribute.name,
                "slug": value.attribute.slug,
                "display_type": value.attribute.display_type,
                "value": value.value,
                "value_slug": value.slug,
                "color_hex": value.color_hex,
            }
            for value in values
        ]


class ProductMediaDetailSerializer(serializers.ModelSerializer):
    variant_public_id = serializers.SerializerMethodField()

    class Meta:
        model = ProductMedia
        fields = (
            "media_type",
            "url",
            "thumbnail_url",
            "alt_text",
            "sort_order",
            "is_primary",
            "variant_public_id",
        )

    def get_variant_public_id(self, obj):
        if obj.variant_id:
            return str(obj.variant.public_id)

        return None


class ProductReviewDetailSerializer(serializers.ModelSerializer):
    media = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = (
            "rating",
            "title",
            "body",
            "is_verified_purchase",
            "helpful_count",
            "created_at",
            "media",
        )

    def get_media(self, obj):
        return [
            {"url": item.url}
            for item in obj.media.all()
        ]


class ProductDetailSerializer(serializers.ModelSerializer):
    category = serializers.SerializerMethodField()
    brand = serializers.SerializerMethodField()
    variants = serializers.SerializerMethodField()
    media = serializers.SerializerMethodField()
    reviews = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            "public_id",
            "name",
            "slug",
            "short_description",
            "description",
            "specifications",
            "category",
            "brand",
            "variants",
            "media",
            "avg_rating",
            "rating_count",
            "reviews",
            "is_returnable",
            "return_window_days",
            "is_cod_available",
            "created_at",
            "updated_at",
        )

    def get_category(self, obj):
        return {
            "id": obj.category_id,
            "name": obj.category.name,
            "slug": obj.category.slug,
        }

    def get_brand(self, obj):
        if not obj.brand or not obj.brand.is_active:
            return None

        return {
            "name": obj.brand.name,
            "slug": obj.brand.slug,
            "logo_url": obj.brand.logo_url,
        }

    def get_variants(self, obj):
        variants = getattr(obj, "public_variants", None)

        if variants is None:
            variants = (
                obj.variants.filter(
                    is_active=True,
                    deleted_at__isnull=True,
                )
                .select_related("inventory")
                .prefetch_related("attribute_values__attribute")
                .order_by("-is_default", "selling_price", "id")
            )

        return ProductVariantDetailSerializer(
            variants,
            many=True,
        ).data

    def get_media(self, obj):
        media_items = getattr(obj, "public_media", None)

        if media_items is None:
            media_items = obj.media.select_related("variant").order_by(
                "-is_primary",
                "sort_order",
                "id",
            )

        return ProductMediaDetailSerializer(
            media_items,
            many=True,
        ).data

    def get_reviews(self, obj):
        reviews = getattr(obj, "public_reviews", None)

        if reviews is None:
            reviews = (
                obj.reviews.filter(status=Review.Status.PUBLISHED)
                .prefetch_related("media")
                .order_by("-created_at")[:10]
            )

        return ProductReviewDetailSerializer(
            reviews,
            many=True,
        ).data


# ----------------------------------------------------------------------------
# Seller product management
# ----------------------------------------------------------------------------

class SellerProductSerializer(serializers.ModelSerializer):
    """Serializer for seller-owned product creation and listing."""

    category = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.filter(is_active=True)
    )

    brand = serializers.PrimaryKeyRelatedField(
        queryset=Brand.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )

    PROTECTED_FIELDS = (
        "seller",
        "status",
        "public_id",
        "deleted_at",
        "avg_rating",
        "rating_count",
        "sales_count",
    )

    class Meta:
        model = Product
        fields = [
            "public_id",
            "name",
            "slug",
            "category",
            "brand",
            "short_description",
            "description",
            "specifications",
            "status",
            "is_returnable",
            "return_window_days",
            "is_cod_available",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "public_id",
            "status",
            "created_at",
            "updated_at",
        ]

    def to_internal_value(self, data):
        supplied = [
            field for field in self.PROTECTED_FIELDS
            if field in data
        ]

        if supplied:
            raise serializers.ValidationError({
                field: ["This field cannot be supplied by the client."]
                for field in supplied
            })

        return super().to_internal_value(data)

    def validate_return_window_days(self, value):
        if value < 0:
            raise serializers.ValidationError(
                "Return window days cannot be negative."
            )
        return value


class SellerProductVariantSerializer(serializers.ModelSerializer):
    """
    Serializer for seller-managed product variants.

    The product relationship is assigned by the view, never by the client.
    """

    attribute_values = serializers.PrimaryKeyRelatedField(
        queryset=AttributeValue.objects.all(),
        many=True,
        required=False,
    )

    PROTECTED_FIELDS = (
        "product",
        "public_id",
        "deleted_at",
        "created_at",
        "updated_at",
    )

    class Meta:
        model = ProductVariant
        fields = (
            "public_id",
            "sku",
            "barcode",
            "name",
            "mrp",
            "selling_price",
            "cost_price",
            "weight_grams",
            "length_mm",
            "width_mm",
            "height_mm",
            "is_default",
            "is_active",
            "attribute_values",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "public_id",
            "created_at",
            "updated_at",
        )

    def to_internal_value(self, data):
        supplied = [
            field for field in self.PROTECTED_FIELDS
            if field in data
        ]

        if supplied:
            raise serializers.ValidationError({
                field: ["This field cannot be supplied by the client."]
                for field in supplied
            })

        return super().to_internal_value(data)

    def validate(self, attrs):
        instance = self.instance

        mrp = attrs.get(
            "mrp",
            instance.mrp if instance else None,
        )
        selling_price = attrs.get(
            "selling_price",
            instance.selling_price if instance else None,
        )

        if mrp is not None and selling_price is not None:
            if mrp < 0:
                raise serializers.ValidationError({
                    "mrp": "MRP cannot be negative."
                })

            if selling_price < 0:
                raise serializers.ValidationError({
                    "selling_price": "Selling price cannot be negative."
                })

            if selling_price > mrp:
                raise serializers.ValidationError({
                    "selling_price": "Selling price cannot exceed MRP."
                })

        for field in (
            "cost_price",
            "weight_grams",
            "length_mm",
            "width_mm",
            "height_mm",
        ):
            value = attrs.get(
                field,
                getattr(instance, field) if instance else None,
            )

            if value is not None and value < 0:
                raise serializers.ValidationError({
                    field: "This value cannot be negative."
                })

        is_active = attrs.get(
            "is_active",
            instance.is_active if instance else True,
        )
        is_default = attrs.get(
            "is_default",
            instance.is_default if instance else False,
        )

        if is_default and not is_active:
            raise serializers.ValidationError({
                "is_default": "An inactive variant cannot be the default variant."
            })

        # An inactive variant must not remain the default.
        if not is_active:
            attrs["is_default"] = False

        attribute_values = attrs.get("attribute_values")

        if attribute_values is not None:
            attribute_ids = [
                value.attribute_id for value in attribute_values
            ]

            if len(attribute_ids) != len(set(attribute_ids)):
                raise serializers.ValidationError({
                    "attribute_values": (
                        "A variant cannot have multiple values "
                        "for the same attribute."
                    )
                })

        return attrs


class SellerProductMediaSerializer(serializers.ModelSerializer):
    """
    Serializer for seller-managed product images and videos.
    """

    variant = serializers.PrimaryKeyRelatedField(
        queryset=ProductVariant.objects.filter(
            deleted_at__isnull=True,
        ),
        required=False,
        allow_null=True,
    )

    url = serializers.URLField()

    thumbnail_url = serializers.URLField(
        required=False,
        allow_null=True,
        allow_blank=True,
    )

    sort_order = serializers.IntegerField(
        min_value=0,
        required=False,
    )

    PROTECTED_FIELDS = (
        "product",
        "created_at",
        "id",
    )

    class Meta:
        model = ProductMedia
        fields = (
            "id",
            "variant",
            "media_type",
            "url",
            "thumbnail_url",
            "alt_text",
            "sort_order",
            "is_primary",
            "created_at",
        )
        read_only_fields = (
            "id",
            "created_at",
        )

    def to_internal_value(self, data):
        supplied = [
            field
            for field in self.PROTECTED_FIELDS
            if field in data
        ]

        if supplied:
            raise serializers.ValidationError({
                field: ["This field cannot be supplied by the client."]
                for field in supplied
            })

        return super().to_internal_value(data)

    def validate_variant(self, value):
        if value is None:
            return value

        product = self.context.get("product")

        if product and value.product_id != product.pk:
            raise serializers.ValidationError(
                "This variant does not belong to this product."
            )

        if value.deleted_at is not None:
            raise serializers.ValidationError(
                "Cannot attach media to a deleted variant."
            )

        return value

    def validate(self, attrs):
        media_type = attrs.get(
            "media_type",
            self.instance.media_type if self.instance else ProductMedia.MediaType.IMAGE,
        )

        is_primary = attrs.get(
            "is_primary",
            self.instance.is_primary if self.instance else False,
        )

        if is_primary and media_type != ProductMedia.MediaType.IMAGE:
            raise serializers.ValidationError({
                "is_primary": "Only image media can be primary."
            })

        return attrs


# ----------------------------------------------------------------------------
# Seller inventory management
# ----------------------------------------------------------------------------

class SellerInventorySerializer(serializers.ModelSerializer):
    """Read inventory and update only inventory configuration."""

    variant_public_id = serializers.UUIDField(
        source="variant.public_id",
        read_only=True,
    )
    sku = serializers.CharField(
        source="variant.sku",
        read_only=True,
    )

    available_quantity = serializers.SerializerMethodField()
    stock_status = serializers.SerializerMethodField()
    is_in_stock = serializers.SerializerMethodField()
    is_orderable = serializers.SerializerMethodField()

    low_stock_threshold = serializers.IntegerField(min_value=0)

    class Meta:
        model = Inventory
        fields = (
            "variant_public_id",
            "sku",
            "quantity_on_hand",
            "quantity_reserved",
            "available_quantity",
            "low_stock_threshold",
            "allow_backorder",
            "stock_status",
            "is_in_stock",
            "is_orderable",
            "updated_at",
        )

        read_only_fields = (
            "variant_public_id",
            "sku",
            "quantity_on_hand",
            "quantity_reserved",
            "available_quantity",
            "stock_status",
            "is_in_stock",
            "is_orderable",
            "updated_at",
        )

    def get_available_quantity(self, obj):
        available, _, _ = inventory_availability(obj)
        return available

    def get_stock_status(self, obj):
        _, stock_status, _ = inventory_availability(obj)
        return stock_status

    def get_is_in_stock(self, obj):
        _, _, is_in_stock = inventory_availability(obj)
        return is_in_stock

    def get_is_orderable(self, obj):
        available, _, _ = inventory_availability(obj)
        return available > 0 or obj.allow_backorder

    def validate(self, attrs):
        instance = self.instance

        allow_backorder = attrs.get(
            "allow_backorder",
            instance.allow_backorder if instance else False,
        )

        if instance and not allow_backorder:
            if instance.quantity_reserved > instance.quantity_on_hand:
                raise serializers.ValidationError({
                    "allow_backorder": (
                        "Backorders cannot be disabled while reserved "
                        "quantity exceeds physical stock."
                    )
                })

        return attrs


class SellerInventoryAdjustmentSerializer(serializers.Serializer):
    """Validate seller-requested physical stock adjustments."""

    ALLOWED_REASONS = (
        InventoryMovement.Reason.MANUAL_ADJUSTMENT,
        InventoryMovement.Reason.DAMAGE,
        InventoryMovement.Reason.CORRECTION,
    )

    change_qty = serializers.IntegerField()

    reason = serializers.ChoiceField(
        choices=[
            (reason, InventoryMovement.Reason(reason).label)
            for reason in ALLOWED_REASONS
        ],
    )

    note = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=5000,
    )

    def validate_change_qty(self, value):
        if value == 0:
            raise serializers.ValidationError(
                "Stock adjustment quantity cannot be zero."
            )

        return value


class SellerInventoryMovementSerializer(serializers.ModelSerializer):
    """Read-only inventory movement history."""

    created_by = serializers.PrimaryKeyRelatedField(
        read_only=True,
    )

    class Meta:
        model = InventoryMovement
        fields = (
            "id",
            "change_qty",
            "on_hand_after",
            "reason",
            "note",
            "created_by",
            "created_at",
        )

        read_only_fields = fields
