from django import forms
from django.contrib import admin
from django.contrib.admin.widgets import FilteredSelectMultiple

from .models import (
    Attribute, AttributeValue, Brand, Category, GSTRateRule, GSTHSNCode,
    Inventory, InventoryMovement, Product, ProductMedia, ProductVariant,
    Review, ReviewMedia, SearchQuery, VariantAttributeValue,
)


class AttributeValueInline(admin.TabularInline):
    model = AttributeValue
    extra = 0


class InventoryInline(admin.StackedInline):
    model = Inventory
    extra = 0
    max_num = 1


class ReviewMediaInline(admin.TabularInline):
    model = ReviewMedia
    extra = 0


class ProductMediaInline(admin.TabularInline):
    model = ProductMedia
    extra = 0
    autocomplete_fields = ("variant",)


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 0
    show_change_link = True
    fields = ("sku", "name", "mrp", "selling_price", "is_default", "is_active", "deleted_at")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "parent", "depth", "sort_order", "is_active")
    list_filter = ("is_active", "depth")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "seller", "category", "brand", "status", "avg_rating", "rating_count")
    list_filter = ("status", "category", "brand")
    search_fields = ("name", "slug", "variants__sku")
    autocomplete_fields = ("category", "brand", "hsn_code")
    readonly_fields = ("public_id", "avg_rating", "rating_count", "search_vector", "created_at", "updated_at")
    inlines = (ProductVariantInline, ProductMediaInline)


class ProductVariantAdminForm(forms.ModelForm):
    attribute_values = forms.ModelMultipleChoiceField(
        queryset=AttributeValue.objects.select_related("attribute").order_by("attribute__name", "sort_order", "value"),
        required=False,
        widget=FilteredSelectMultiple("Attribute values", is_stacked=False),
    )

    class Meta:
        model = ProductVariant
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["attribute_values"].initial = self.instance.attribute_values.all()


@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    form = ProductVariantAdminForm
    list_display = ("sku", "product", "selling_price", "mrp", "is_default", "is_active")
    list_filter = ("is_active", "is_default")
    search_fields = ("sku", "product__name")
    autocomplete_fields = ("product",)
    inlines = (InventoryInline,)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        selected = form.cleaned_data.get("attribute_values", [])
        VariantAttributeValue.objects.filter(variant=obj).delete()
        VariantAttributeValue.objects.bulk_create([
            VariantAttributeValue(variant=obj, attribute_value=value) for value in selected
        ])


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active")
    search_fields = ("name", "slug")


@admin.register(Attribute)
class AttributeAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_type", "is_filterable")
    inlines = (AttributeValueInline,)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("product", "user", "rating", "status", "is_verified_purchase", "created_at")
    list_filter = ("status", "rating", "is_verified_purchase")
    search_fields = ("product__name", "user__email", "title", "body")
    inlines = (ReviewMediaInline,)


@admin.register(Inventory)
class InventoryAdmin(admin.ModelAdmin):
    list_display = ("variant", "quantity_on_hand", "quantity_reserved", "low_stock_threshold", "allow_backorder")
    search_fields = ("variant__sku", "variant__product__name")


@admin.register(InventoryMovement)
class InventoryMovementAdmin(admin.ModelAdmin):
    list_display = ("variant", "change_qty", "on_hand_after", "reason", "created_at")
    list_filter = ("reason",)
    readonly_fields = tuple(field.name for field in InventoryMovement._meta.fields)


@admin.register(GSTHSNCode)
class GSTHSNCodeAdmin(admin.ModelAdmin):
    search_fields = ("code", "description")


@admin.register(GSTRateRule)
class GSTRateRuleAdmin(admin.ModelAdmin):
    list_display = ("hsn_code", "min_unit_price", "max_unit_price", "gst_rate", "effective_from", "effective_to")
    list_filter = ("hsn_code",)


@admin.register(ProductMedia)
class ProductMediaAdmin(admin.ModelAdmin):
    list_display = ("product", "variant", "media_type", "is_primary", "sort_order")
    autocomplete_fields = ("product", "variant")


@admin.register(ReviewMedia)
class ReviewMediaAdmin(admin.ModelAdmin):
    list_display = ("review", "url")


@admin.register(SearchQuery)
class SearchQueryAdmin(admin.ModelAdmin):
    list_display = ("query_text", "result_count", "platform", "created_at")
    list_filter = ("platform",)
    search_fields = ("query_text",)
    readonly_fields = tuple(field.name for field in SearchQuery._meta.fields)


admin.site.register(AttributeValue)
