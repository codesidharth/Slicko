
from django.urls import path

from .views import (
    AdminCategoryDetailView,
    AdminCategoryListCreateView,
    BrandListView,
    CategoryDetailView,
    CategoryTreeView,
    ProductListView,
    ProductDetailView,
    SellerProductListCreateView,
    SellerProductDetailView,
    SellerProductVariantListCreateView,
    SellerProductVariantDetailView,
    SellerProductMediaListCreateView,
    SellerProductMediaDetailView,
    SellerInventoryView,
    SellerInventoryMovementListView,
)

app_name = "catalog"

urlpatterns = [
    # Public category APIs
    path(
        "categories/",
        CategoryTreeView.as_view(),
        name="category-tree",
    ),
    path(
        "categories/<slug:slug>/",
        CategoryDetailView.as_view(),
        name="category-detail",
    ),

    # Public brand API (feeds the storefront brand filter)
    path(
        "brands/",
        BrandListView.as_view(),
        name="brand-list",
    ),

    # Public product APIs
    path(
        "products/",
        ProductListView.as_view(),
        name="product-list",
    ),
    path(
        "products/<slug:slug>/",
        ProductDetailView.as_view(),
        name="product-detail",
    ),

    # Admin category APIs
    path(
        "admin/categories/",
        AdminCategoryListCreateView.as_view(),
        name="admin-category-list-create",
    ),
    path(
        "admin/categories/<int:pk>/",
        AdminCategoryDetailView.as_view(),
        name="admin-category-detail",
    ),

    # Seller product APIs
    path(
        "sellers/<int:seller_id>/products/",
        SellerProductListCreateView.as_view(),
        name="seller-product-list-create",
    ),
    path(
        "sellers/<int:seller_id>/products/<uuid:public_id>/",
        SellerProductDetailView.as_view(),
        name="seller-product-detail",
    ),

    # Seller product variant APIs
    path(
        "sellers/<int:seller_id>/products/<uuid:public_id>/variants/",
        SellerProductVariantListCreateView.as_view(),
        name="seller-product-variant-list-create",
    ),
    path(
        "sellers/<int:seller_id>/products/<uuid:public_id>/variants/<uuid:variant_public_id>/",
        SellerProductVariantDetailView.as_view(),
        name="seller-product-variant-detail",
    ),

    # Seller product media APIs
    path(
        "sellers/<int:seller_id>/products/<uuid:public_id>/media/",
        SellerProductMediaListCreateView.as_view(),
        name="seller-product-media-list-create",
    ),
    path(
        "sellers/<int:seller_id>/products/<uuid:public_id>/media/<int:media_id>/",
        SellerProductMediaDetailView.as_view(),
        name="seller-product-media-detail",
    ),

    # Seller inventory APIs
    path(
        "sellers/<int:seller_id>/products/<uuid:public_id>/variants/<uuid:variant_public_id>/inventory/",
        SellerInventoryView.as_view(),
        name="seller-inventory",
    ),
    path(
        "sellers/<int:seller_id>/products/<uuid:public_id>/variants/<uuid:variant_public_id>/inventory/movements/",
        SellerInventoryMovementListView.as_view(),
        name="seller-inventory-movements",
    ),
]
