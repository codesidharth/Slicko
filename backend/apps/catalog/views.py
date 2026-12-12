
from collections import defaultdict
from decimal import Decimal, InvalidOperation


from django.contrib.postgres.search import SearchQuery, SearchRank
from django.db import IntegrityError, connections, router, transaction
from django.db.models import (
    Case,
    Count,
    DecimalField,
    Exists,
    IntegerField,
    OuterRef,
    Prefetch,
    Q,
    Subquery,
    Value,
    When,
)
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Seller
from rest_framework.pagination import LimitOffsetPagination

from common.permissions import (
    IsStaffOrAdmin,
    CanManageSellerProducts,
    CanManageSellerInventory,
)

from .models import (
    Category,
    Product,
    ProductVariant,
    ProductMedia,
    Brand,
    Review,
    Inventory,
    InventoryMovement,
)
from .serializers import (
    CategoryAdminSerializer,
    ProductListSerializer,
    ProductDetailSerializer,
    SellerProductSerializer,
    SellerProductVariantSerializer,
    SellerInventorySerializer,
    SellerInventoryAdjustmentSerializer,
    SellerInventoryMovementSerializer,
    SellerProductMediaSerializer,
)

# ----------------------------------------------------------------------------
# Shared category helpers
# ----------------------------------------------------------------------------

def _active_category_tree_data():
    """
    Build the public tree from active roots.

    Descendants of inactive categories are intentionally excluded,
    even if those descendants are individually marked active.
    """
    categories = list(
        Category.objects.filter(is_active=True).order_by(
            "sort_order",
            "name",
        )
    )

    children_by_parent = defaultdict(list)

    for category in categories:
        children_by_parent[category.parent_id].append(category)

    def collect_visible(node):
        result = [node]

        for child in children_by_parent.get(node.pk, []):
            result.extend(collect_visible(child))

        return result

    roots = children_by_parent.get(None, [])

    visible_ids_by_category = {}

    for root in roots:
        for category in collect_visible(root):
            visible_ids_by_category[category.pk] = [
                item.pk for item in collect_visible(category)
            ]

    return roots, children_by_parent, visible_ids_by_category


def _product_counts(visible_ids_by_category):
    """Count purchasable (active, non-deleted, with an active variant) products in each visible category subtree."""

    all_category_ids = {
        category_id
        for ids in visible_ids_by_category.values()
        for category_id in ids
    }

    counts = dict(
        Product.objects.filter(
            category_id__in=all_category_ids,
            status=Product.Status.ACTIVE,
            deleted_at__isnull=True,
        )
        # Match the public product list: a product needs an active variant
        # to be purchasable, so only those count toward a category total.
        .filter(
            Exists(
                ProductVariant.objects.filter(
                    product_id=OuterRef("pk"),
                    is_active=True,
                    deleted_at__isnull=True,
                )
            )
        )
        .values("category_id")
        .annotate(total=Count("id"))
        .values_list("category_id", "total")
    )

    return {
        category_id: sum(
            counts.get(child_id, 0)
            for child_id in child_ids
        )
        for category_id, child_ids in visible_ids_by_category.items()
    }


def _serialize_category_tree(category, children_by_parent, counts):
    return {
        "id": category.pk,
        "name": category.name,
        "slug": category.slug,
        "description": category.description,
        "image_url": category.image_url,
        "depth": category.depth,
        "product_count": counts.get(category.pk, 0),
        "children": [
            _serialize_category_tree(child, children_by_parent, counts)
            for child in children_by_parent.get(category.pk, [])
        ],
    }


def _has_active_ancestors(category):
    parent = category.parent

    while parent is not None:
        if not parent.is_active:
            return False

        parent = parent.parent

    return True


def _category_is_public(category):
    return category.is_active and _has_active_ancestors(category)


# ----------------------------------------------------------------------------
# Public category APIs
# ----------------------------------------------------------------------------

class CategoryTreeView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "catalog_read"

    def get(self, request):
        roots, children_by_parent, visible_ids = (
            _active_category_tree_data()
        )
        counts = _product_counts(visible_ids)

        return Response([
            _serialize_category_tree(root, children_by_parent, counts)
            for root in roots
        ])


class CategoryDetailView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "catalog_read"

    def get(self, request, slug):
        category = get_object_or_404(Category, slug=slug)

        if not _category_is_public(category):
            return Response(
                {"detail": "Category not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        ancestors = []
        parent = category.parent

        while parent is not None:
            ancestors.append({
                "id": parent.pk,
                "name": parent.name,
                "slug": parent.slug,
            })

            parent = parent.parent

        ancestors.reverse()

        _, children_by_parent, visible_ids = (
            _active_category_tree_data()
        )
        counts = _product_counts(visible_ids)

        return Response({
            "id": category.pk,
            "name": category.name,
            "slug": category.slug,
            "description": category.description,
            "image_url": category.image_url,
            "depth": category.depth,
            "product_count": counts.get(category.pk, 0),
            "breadcrumbs": ancestors,
            "children": [
                _serialize_category_tree(
                    child,
                    children_by_parent,
                    counts,
                )
                for child in children_by_parent.get(category.pk, [])
            ],
        })


# ----------------------------------------------------------------------------
# Public brand API
# ----------------------------------------------------------------------------

class BrandListView(APIView):
    """
    Public list of brands that currently have at least one purchasable product.

    Powers the brand filter in the storefront. Optional query parameters keep
    the list consistent with the product list the shopper is looking at:

    - ``category``: slug; limits brands to that category subtree.
    - ``search``: text; limits brands to products matching the same search
      the public product list uses.
    """

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "catalog_read"

    def get(self, request):
        _, _, visible_ids = _active_category_tree_data()

        visible_category_ids = {
            category_id
            for ids in visible_ids.values()
            for category_id in ids
        }

        products = Product.objects.filter(
            status=Product.Status.ACTIVE,
            deleted_at__isnull=True,
            category_id__in=visible_category_ids,
            brand__is_active=True,
        ).filter(
            Exists(
                ProductVariant.objects.filter(
                    product_id=OuterRef("pk"),
                    is_active=True,
                    deleted_at__isnull=True,
                )
            )
        )

        category_slug = request.query_params.get("category")

        if category_slug:
            category = get_object_or_404(Category, slug=category_slug)

            if not _category_is_public(category):
                raise ValidationError({
                    "category": "Invalid or inactive category."
                })

            products = products.filter(
                category_id__in=visible_ids.get(category.pk, [])
            )

        search = request.query_params.get("search", "").strip()

        if search:
            # Reuse the exact search rules of the public product list.
            products = ProductListView()._apply_search(products, search)

        brands = (
            products
            .values(
                "brand_id",
                "brand__name",
                "brand__slug",
                "brand__logo_url",
            )
            .annotate(product_count=Count("id", distinct=True))
            .order_by("brand__name")
        )

        return Response([
            {
                "id": row["brand_id"],
                "name": row["brand__name"],
                "slug": row["brand__slug"],
                "logo_url": row["brand__logo_url"],
                "product_count": row["product_count"],
            }
            for row in brands
        ])


# ----------------------------------------------------------------------------
# Admin category APIs
# ----------------------------------------------------------------------------

class AdminCategoryListCreateView(APIView):
    permission_classes = [IsStaffOrAdmin]
    throttle_scope = "admin_catalog"

    def get(self, request):
        categories = Category.objects.all().order_by(
            "path",
            "sort_order",
            "name",
        )

        serializer = CategoryAdminSerializer(
            categories,
            many=True,
        )

        return Response(serializer.data)

    def post(self, request):
        serializer = CategoryAdminSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            with transaction.atomic():
                category = serializer.save()

        except (ValueError, IntegrityError) as exc:
            raise ValidationError({"detail": str(exc)})

        return Response(
            CategoryAdminSerializer(category).data,
            status=status.HTTP_201_CREATED,
        )


class AdminCategoryDetailView(APIView):
    permission_classes = [IsStaffOrAdmin]
    throttle_scope = "admin_catalog"

    def get_object(self, pk):
        return get_object_or_404(Category, pk=pk)

    def patch(self, request, pk):
        category = self.get_object(pk)

        serializer = CategoryAdminSerializer(
            category,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)

        try:
            with transaction.atomic():
                category = serializer.save()

        except (ValueError, IntegrityError) as exc:
            raise ValidationError({"detail": str(exc)})

        return Response(CategoryAdminSerializer(category).data)

    def delete(self, request, pk):
        category = self.get_object(pk)

        if category.children.exists():
            return Response(
                {
                    "detail": (
                        "Cannot delete a category that has child categories."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if Product.objects.filter(category=category).exists():
            return Response(
                {
                    "detail": (
                        "Cannot delete a category that has products."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        category.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------------------
# Public product APIs
# ----------------------------------------------------------------------------

class ProductDetailView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "catalog_read"

    def get(self, request, slug):
        active_variants = (
            ProductVariant.objects
            .filter(
                is_active=True,
                deleted_at__isnull=True,
            )
            .select_related("inventory")
            .prefetch_related("attribute_values__attribute")
            .order_by("-is_default", "selling_price", "id")
        )

        public_media = (
            ProductMedia.objects
            .select_related("variant")
            .order_by("-is_primary", "sort_order", "id")
        )

        read_db = router.db_for_read(Review)

        supports_sliced_prefetch = bool(
            getattr(
                connections[read_db].features,
                "supports_over_clause",
                False,
            )
        )

        base_prefetch = [
            Prefetch(
                "variants",
                queryset=active_variants,
                to_attr="public_variants",
            ),
            Prefetch(
                "media",
                queryset=public_media,
                to_attr="public_media",
            ),
        ]

        if supports_sliced_prefetch:
            sliced_reviews = (
                Review.objects
                .filter(status=Review.Status.PUBLISHED)
                .prefetch_related("media")
                .order_by("-created_at")[:10]
            )

            base_prefetch.append(
                Prefetch(
                    "reviews",
                    queryset=sliced_reviews,
                    to_attr="public_reviews",
                )
            )

        product = get_object_or_404(
            Product.objects
            .select_related("category", "brand")
            .prefetch_related(*base_prefetch),
            slug=slug,
            status=Product.Status.ACTIVE,
            deleted_at__isnull=True,
        )

        if not _category_is_public(product.category):
            raise Http404("Product not found.")

        if not supports_sliced_prefetch:
            product.public_reviews = list(
                Review.objects
                .filter(
                    product=product,
                    status=Review.Status.PUBLISHED,
                )
                .prefetch_related("media")
                .order_by("-created_at")[:10]
            )

        serializer = ProductDetailSerializer(product)

        return Response(serializer.data)



class ProductListView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "catalog_search"

    SORT_OPTIONS = {
        "newest": ("-created_at",),
        "price_asc": ("min_price", "name"),
        "price_desc": ("-min_price", "name"),
        "popularity": ("-sales_count", "-avg_rating"),
        "rating": ("-avg_rating", "-rating_count"),
        "relevance": ("-relevance",),
    }

    def get_decimal_param(self, request, name):
        value = request.query_params.get(name)

        if value is None:
            return None

        try:
            result = Decimal(value)

        except (InvalidOperation, ValueError):
            raise ValidationError({
                name: "Enter a valid price."
            })

        if not result.is_finite() or result < 0:
            raise ValidationError({
                name: "Price must be a non-negative number."
            })

        return result

    def _is_postgres(self, queryset):
        db_alias = router.db_for_read(queryset.model)

        return connections[db_alias].vendor == "postgresql"

    def _apply_search(self, queryset, search):
        text_filter = (
            Q(name__icontains=search)
            | Q(short_description__icontains=search)
            | Q(description__icontains=search)
        )

        if not self._is_postgres(queryset):
            return queryset.filter(text_filter)

        fts_filter = Q(
            search_vector=SearchQuery(
                search,
                search_type="websearch",
            )
        )

        return queryset.filter(fts_filter | text_filter)

    def _apply_relevance(self, queryset, search):
        """
        Rank products by search relevance.

        PostgreSQL:
            Uses the database full-text search ranking.

        Other databases:
            Uses text-match priority as a fallback.
        """

        if self._is_postgres(queryset):
            search_query = SearchQuery(
                search,
                search_type="websearch",
            )

            return queryset.annotate(
                relevance=SearchRank(
                    "search_vector",
                    search_query,
                )
            )

        return queryset.annotate(
            relevance=Case(
                When(
                    name__iexact=search,
                    then=Value(5),
                ),
                When(
                    name__istartswith=search,
                    then=Value(4),
                ),
                When(
                    name__icontains=search,
                    then=Value(3),
                ),
                When(
                    short_description__icontains=search,
                    then=Value(2),
                ),
                When(
                    description__icontains=search,
                    then=Value(1),
                ),
                default=Value(0),
                output_field=IntegerField(),
            )
        )

    def get(self, request):
        # ------------------------------------------------------------
        # Public category visibility
        # ------------------------------------------------------------

        _, _, visible_ids = _active_category_tree_data()

        visible_category_ids = {
            category_id
            for ids in visible_ids.values()
            for category_id in ids
        }

        # ------------------------------------------------------------
        # Price filters
        # ------------------------------------------------------------

        min_price = self.get_decimal_param(request, "min_price")
        max_price = self.get_decimal_param(request, "max_price")

        if min_price is not None and max_price is not None:
            if min_price > max_price:
                raise ValidationError({
                    "price": "min_price cannot exceed max_price."
                })

        has_price_filter = (
            min_price is not None or max_price is not None
        )

        # When price filtering is active, show the cheapest matching
        # variant. Otherwise, prefer the default variant.

        variant_order = (
            ("selling_price", "-is_default", "id")
            if has_price_filter
            else ("-is_default", "selling_price", "id")
        )

        base_variant_qs = ProductVariant.objects.filter(
            is_active=True,
            deleted_at__isnull=True,
        )

        if min_price is not None:
            base_variant_qs = base_variant_qs.filter(
                selling_price__gte=min_price
            )

        if max_price is not None:
            base_variant_qs = base_variant_qs.filter(
                selling_price__lte=max_price
            )

        active_variants = (
            base_variant_qs
            .select_related("inventory")
            .order_by(*variant_order)
        )

        # ------------------------------------------------------------
        # Matching product variants
        # ------------------------------------------------------------

        correlated_matching_variants = ProductVariant.objects.filter(
            product_id=OuterRef("pk"),
            is_active=True,
            deleted_at__isnull=True,
        )

        if min_price is not None:
            correlated_matching_variants = (
                correlated_matching_variants.filter(
                    selling_price__gte=min_price
                )
            )

        if max_price is not None:
            correlated_matching_variants = (
                correlated_matching_variants.filter(
                    selling_price__lte=max_price
                )
            )

        cheapest_matching_price_subquery = (
            correlated_matching_variants
            .order_by("selling_price", "-is_default", "id")
            .values("selling_price")[:1]
        )

        # ------------------------------------------------------------
        # Public product images
        # ------------------------------------------------------------

        public_images = (
            ProductMedia.objects
            .filter(media_type=ProductMedia.MediaType.IMAGE)
            .order_by("-is_primary", "sort_order", "id")
        )

        # ------------------------------------------------------------
        # Base product queryset
        # ------------------------------------------------------------

        products = (
            Product.objects
            .filter(
                status=Product.Status.ACTIVE,
                deleted_at__isnull=True,
                category_id__in=visible_category_ids,
            )
            .filter(Exists(correlated_matching_variants))
            .annotate(
                min_price=Subquery(
                    cheapest_matching_price_subquery,
                    output_field=DecimalField(
                        max_digits=12,
                        decimal_places=2,
                    ),
                )
            )
            .select_related("category", "brand")
            .prefetch_related(
                Prefetch(
                    "variants",
                    queryset=active_variants,
                    to_attr="public_variants",
                ),
                Prefetch(
                    "media",
                    queryset=public_images,
                    to_attr="public_media",
                ),
            )
            .distinct()
        )

        # ------------------------------------------------------------
        # Search
        # ------------------------------------------------------------

        search = request.query_params.get("search", "").strip()

        if search:
            products = self._apply_search(products, search)

        # ------------------------------------------------------------
        # Category filter
        # Includes descendants
        # ------------------------------------------------------------

        category_slug = request.query_params.get("category")

        if category_slug:
            category = get_object_or_404(
                Category,
                slug=category_slug,
            )

            if not _category_is_public(category):
                raise ValidationError({
                    "category": "Invalid or inactive category."
                })

            subtree_ids = visible_ids.get(category.pk, [])

            products = products.filter(
                category_id__in=subtree_ids
            )

        # ------------------------------------------------------------
        # Brand filter
        # ------------------------------------------------------------

        brand_slug = request.query_params.get("brand")

        if brand_slug:
            brand = get_object_or_404(
                Brand,
                slug=brand_slug,
                is_active=True,
            )

            products = products.filter(brand=brand)

        # ------------------------------------------------------------
        # Sorting
        # ------------------------------------------------------------

        sort = request.query_params.get("sort", "newest")

        if sort not in self.SORT_OPTIONS:
            raise ValidationError({
                "sort": (
                    "Invalid sort option. Choose: "
                    "newest, price_asc, price_desc, "
                    "popularity, rating, relevance."
                )
            })

        if sort == "relevance":
            if not search:
                raise ValidationError({
                    "sort": "Relevance sorting requires a search term."
                })

            products = self._apply_relevance(
                products,
                search,
            )

        products = products.order_by(
            *self.SORT_OPTIONS[sort],
            "id",
        )

        # ------------------------------------------------------------
        # Pagination
        # ------------------------------------------------------------

        try:
            page = int(request.query_params.get("page", 1))
            page_size = int(request.query_params.get("page_size", 20))

        except (TypeError, ValueError):
            raise ValidationError({
                "pagination": "Page and page_size must be integers."
            })

        if page < 1:
            raise ValidationError({
                "page": "Page must be at least 1."
            })

        if page_size < 1 or page_size > 100:
            raise ValidationError({
                "page_size": "Page size must be between 1 and 100."
            })

        total_count = products.count()
        total_pages = (total_count + page_size - 1) // page_size

        start = (page - 1) * page_size
        end = start + page_size

        page_products = products[start:end]

        serializer = ProductListSerializer(
            page_products,
            many=True,
        )

        return Response({
            "count": total_count,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "next": page + 1 if page < total_pages else None,
            "previous": (
                page - 1
                if page > 1 and page <= total_pages + 1
                else None
            ),
            "results": serializer.data,
        })


# ----------------------------------------------------------------------------
# Seller product management
# ----------------------------------------------------------------------------

class SellerProductListCreateView(APIView):
    """
    List and create products belonging to a specific seller.
    """

    permission_classes = [CanManageSellerProducts]

    def get_seller(self):
        return get_object_or_404(
            Seller,
            pk=self.kwargs["seller_id"],
            status=Seller.Status.ACTIVE,
        )

    def get(self, request, seller_id):
        seller = self.get_seller()

        products = (
            Product.objects.filter(
                seller=seller,
                deleted_at__isnull=True,
            )
            .select_related("category", "brand")
            .order_by("-created_at", "-id")
        )

        serializer = SellerProductSerializer(
            products,
            many=True,
        )

        return Response(serializer.data)

    def post(self, request, seller_id):
        seller = self.get_seller()

        serializer = SellerProductSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        category = serializer.validated_data["category"]

        if not _category_is_public(category):
            raise ValidationError({
                "category": (
                    "Choose a category that belongs to an active category tree."
                )
            })

        product = serializer.save(seller=seller)

        return Response(
            SellerProductSerializer(product).data,
            status=status.HTTP_201_CREATED,
        )


class SellerProductDetailView(APIView):
    """
    Retrieve, update, or archive a product belonging to a seller.
    """

    permission_classes = [CanManageSellerProducts]

    def get_seller(self):
        return get_object_or_404(
            Seller,
            pk=self.kwargs["seller_id"],
            status=Seller.Status.ACTIVE,
        )

    def get_product(self, request, seller_id, public_id):
        seller = self.get_seller()

        product = get_object_or_404(
            Product.objects.select_related(
                "seller",
                "category",
                "brand",
            ),
            seller=seller,
            public_id=public_id,
            deleted_at__isnull=True,
        )

        self.check_object_permissions(request, product)

        return product

    def get(self, request, seller_id, public_id):
        product = self.get_product(
            request,
            seller_id,
            public_id,
        )

        serializer = SellerProductSerializer(product)

        return Response(serializer.data)

    def put(self, request, seller_id, public_id):
        return self.update_product(
            request,
            seller_id,
            public_id,
            partial=False,
        )

    def patch(self, request, seller_id, public_id):
        return self.update_product(
            request,
            seller_id,
            public_id,
            partial=True,
        )

    def update_product(self, request, seller_id, public_id, partial):
        product = self.get_product(
            request,
            seller_id,
            public_id,
        )

        serializer = SellerProductSerializer(
            product,
            data=request.data,
            partial=partial,
        )

        serializer.is_valid(raise_exception=True)

        category = serializer.validated_data.get("category")

        if category is not None and not _category_is_public(category):
            raise ValidationError({
                "category": (
                    "Choose a category that belongs to an active category tree."
                )
            })

        product = serializer.save()

        return Response(
            SellerProductSerializer(product).data,
            status=status.HTTP_200_OK,
        )

    def delete(self, request, seller_id, public_id):
        product = self.get_product(
            request,
            seller_id,
            public_id,
        )

        product.status = Product.Status.ARCHIVED
        product.deleted_at = timezone.now()

        product.save(
            update_fields=[
                "status",
                "deleted_at",
                "updated_at",
            ]
        )

        return Response(status=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------------------
# Seller product variant list and create
# ----------------------------------------------------------------------------

class SellerProductVariantListCreateView(APIView):
    """
    List and create variants for a product belonging to a seller.
    """

    permission_classes = [CanManageSellerProducts]

    def get_product(self, request, seller_id, public_id):
        seller = get_object_or_404(
            Seller,
            pk=seller_id,
            status=Seller.Status.ACTIVE,
        )

        product = get_object_or_404(
            Product.objects.select_related("seller"),
            seller=seller,
            public_id=public_id,
            deleted_at__isnull=True,
        )

        self.check_object_permissions(request, product)

        return product

    def get(self, request, seller_id, public_id):
        product = self.get_product(
            request,
            seller_id,
            public_id,
        )

        variants = (
            ProductVariant.objects
            .filter(
                product=product,
                deleted_at__isnull=True,
            )
            .prefetch_related("attribute_values")
            .order_by("-is_default", "created_at", "id")
        )

        serializer = SellerProductVariantSerializer(
            variants,
            many=True,
        )

        return Response(serializer.data)

    def post(self, request, seller_id, public_id):
        product = self.get_product(
            request,
            seller_id,
            public_id,
        )

        serializer = SellerProductVariantSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        try:
            with transaction.atomic():
                # Lock the product while creating a default variant.
                locked_product = (
                    Product.objects
                    .select_for_update()
                    .get(pk=product.pk)
                )

                if serializer.validated_data.get("is_default") is True:
                    ProductVariant.objects.filter(
                        product=locked_product,
                        is_default=True,
                        deleted_at__isnull=True,
                    ).update(
                        is_default=False,
                        updated_at=timezone.now(),
                    )

                variant = serializer.save(product=locked_product)

        except IntegrityError:
            raise ValidationError({
                "detail": (
                    "The variant could not be created. "
                    "Check that the SKU is unique and that the product "
                    "does not already have another default variant."
                )
            })

        return Response(
            SellerProductVariantSerializer(variant).data,
            status=status.HTTP_201_CREATED,
        )


# ----------------------------------------------------------------------------
# Seller product variant detail, update and soft-delete
# ----------------------------------------------------------------------------

class SellerProductVariantDetailView(APIView):
    """
    Retrieve, update, and soft-delete a variant belonging to a seller's product.
    """

    permission_classes = [CanManageSellerProducts]

    def get_product(self, request, seller_id, public_id):
        seller = get_object_or_404(
            Seller,
            pk=seller_id,
            status=Seller.Status.ACTIVE,
        )

        product = get_object_or_404(
            Product.objects.select_related("seller"),
            seller=seller,
            public_id=public_id,
            deleted_at__isnull=True,
        )

        self.check_object_permissions(request, product)

        return product

    def get_variant(
        self,
        request,
        seller_id,
        public_id,
        variant_public_id,
    ):
        product = self.get_product(
            request,
            seller_id,
            public_id,
        )

        variant = get_object_or_404(
            ProductVariant.objects.prefetch_related(
                "attribute_values",
            ),
            product=product,
            public_id=variant_public_id,
            deleted_at__isnull=True,
        )

        return product, variant

    def get(
        self,
        request,
        seller_id,
        public_id,
        variant_public_id,
    ):
        _, variant = self.get_variant(
            request,
            seller_id,
            public_id,
            variant_public_id,
        )

        serializer = SellerProductVariantSerializer(variant)

        return Response(serializer.data)

    def put(
        self,
        request,
        seller_id,
        public_id,
        variant_public_id,
    ):
        return self.update_variant(
            request,
            seller_id,
            public_id,
            variant_public_id,
            partial=False,
        )

    def patch(
        self,
        request,
        seller_id,
        public_id,
        variant_public_id,
    ):
        return self.update_variant(
            request,
            seller_id,
            public_id,
            variant_public_id,
            partial=True,
        )

    def update_variant(
        self,
        request,
        seller_id,
        public_id,
        variant_public_id,
        partial,
    ):
        product, variant = self.get_variant(
            request,
            seller_id,
            public_id,
            variant_public_id,
        )

        serializer = SellerProductVariantSerializer(
            variant,
            data=request.data,
            partial=partial,
        )

        serializer.is_valid(raise_exception=True)

        try:
            with transaction.atomic():
                # Lock the parent product to serialize default changes.
                locked_product = (
                    Product.objects
                    .select_for_update()
                    .get(pk=product.pk)
                )

                if serializer.validated_data.get("is_default") is True:
                    ProductVariant.objects.filter(
                        product=locked_product,
                        is_default=True,
                        deleted_at__isnull=True,
                    ).exclude(
                        pk=variant.pk,
                    ).update(
                        is_default=False,
                        updated_at=timezone.now(),
                    )

                variant = serializer.save()

        except IntegrityError:
            raise ValidationError({
                "detail": (
                    "The variant could not be updated. "
                    "Check that the SKU is unique and that the "
                    "default-variant constraint is satisfied."
                )
            })

        return Response(
            SellerProductVariantSerializer(variant).data,
            status=status.HTTP_200_OK,
        )

    def delete(
        self,
        request,
        seller_id,
        public_id,
        variant_public_id,
    ):
        product, variant = self.get_variant(
            request,
            seller_id,
            public_id,
            variant_public_id,
        )

        try:
            with transaction.atomic():
                Product.objects.select_for_update().get(
                    pk=product.pk
                )

                variant.is_active = False
                variant.is_default = False
                variant.deleted_at = timezone.now()

                variant.save(
                    update_fields=[
                        "is_active",
                        "is_default",
                        "deleted_at",
                        "updated_at",
                    ]
                )

        except IntegrityError:
            raise ValidationError({
                "detail": "The variant could not be deleted."
            })

        return Response(status=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------------------
# Seller product media management
# ----------------------------------------------------------------------------

class SellerProductMediaListCreateView(APIView):
    """
    List and add product-level or variant-level media.
    """

    permission_classes = [CanManageSellerProducts]

    def get_product(self, request, seller_id, public_id):
        seller = get_object_or_404(
            Seller,
            pk=seller_id,
            status=Seller.Status.ACTIVE,
        )

        product = get_object_or_404(
            Product,
            seller=seller,
            public_id=public_id,
            deleted_at__isnull=True,
        )

        self.check_object_permissions(request, product)

        return product

    def get(self, request, seller_id, public_id):
        product = self.get_product(request, seller_id, public_id)

        media = ProductMedia.objects.filter(
            product=product,
        ).select_related(
            "variant",
        ).order_by(
            "-is_primary",
            "sort_order",
            "id",
        )

        serializer = SellerProductMediaSerializer(
            media,
            many=True,
            context={"product": product},
        )

        return Response(serializer.data)

    def post(self, request, seller_id, public_id):
        product = self.get_product(request, seller_id, public_id)

        serializer = SellerProductMediaSerializer(
            data=request.data,
            context={"product": product},
        )

        serializer.is_valid(raise_exception=True)

        try:
            with transaction.atomic():
                locked_product = Product.objects.select_for_update().get(
                    pk=product.pk,
                )

                validated_variant = serializer.validated_data.get("variant")

                if serializer.validated_data.get("is_primary", False):
                    siblings = ProductMedia.objects.filter(
                        product=locked_product,
                        variant=validated_variant,
                        is_primary=True,
                    )

                    siblings.update(is_primary=False)

                media = serializer.save(product=locked_product)

        except IntegrityError:
            raise ValidationError({
                "detail": "The product media could not be created."
            })

        return Response(
            SellerProductMediaSerializer(
                media,
                context={"product": product},
            ).data,
            status=status.HTTP_201_CREATED,
        )


class SellerProductMediaDetailView(APIView):
    """
    Update or delete media belonging to a seller product.
    """

    permission_classes = [CanManageSellerProducts]

    def get_media(self, request, seller_id, public_id, media_id):
        seller = get_object_or_404(
            Seller,
            pk=seller_id,
            status=Seller.Status.ACTIVE,
        )

        product = get_object_or_404(
            Product,
            seller=seller,
            public_id=public_id,
            deleted_at__isnull=True,
        )

        self.check_object_permissions(request, product)

        media = get_object_or_404(
            ProductMedia,
            pk=media_id,
            product=product,
        )

        return product, media

    def patch(self, request, seller_id, public_id, media_id):
        product, media = self.get_media(
            request,
            seller_id,
            public_id,
            media_id,
        )

        serializer = SellerProductMediaSerializer(
            media,
            data=request.data,
            partial=True,
            context={"product": product},
        )

        serializer.is_valid(raise_exception=True)

        # Media cannot be moved to another variant through PATCH.
        if "variant" in serializer.validated_data:
            new_variant = serializer.validated_data["variant"]

            if (
                new_variant.pk if new_variant else None
            ) != media.variant_id:
                raise ValidationError({
                    "variant": "Media cannot be moved to another variant."
                })

        try:
            with transaction.atomic():
                locked_product = Product.objects.select_for_update().get(
                    pk=product.pk,
                )

                if serializer.validated_data.get("is_primary") is True:
                    ProductMedia.objects.filter(
                        product=locked_product,
                        variant_id=media.variant_id,
                        is_primary=True,
                    ).exclude(
                        pk=media.pk,
                    ).update(
                        is_primary=False,
                    )

                media = serializer.save()

        except IntegrityError:
            raise ValidationError({
                "detail": "The product media could not be updated."
            })

        return Response(
            SellerProductMediaSerializer(
                media,
                context={"product": product},
            ).data,
            status=status.HTTP_200_OK,
        )

    def delete(self, request, seller_id, public_id, media_id):
        product, media = self.get_media(
            request,
            seller_id,
            public_id,
            media_id,
        )

        media.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)

# ----------------------------------------------------------------------------
# Seller inventory management
# ----------------------------------------------------------------------------

class SellerInventoryView(APIView):
    """
    Retrieve inventory, update inventory settings, and adjust physical stock.
    """

    permission_classes = [CanManageSellerInventory]

    def get_variant(
        self,
        request,
        seller_id,
        public_id,
        variant_public_id,
    ):
        seller = get_object_or_404(
            Seller,
            pk=seller_id,
            status=Seller.Status.ACTIVE,
        )

        product = get_object_or_404(
            Product.objects.select_related("seller"),
            seller=seller,
            public_id=public_id,
            deleted_at__isnull=True,
        )

        self.check_object_permissions(request, product)

        variant = get_object_or_404(
            ProductVariant,
            product=product,
            public_id=variant_public_id,
            deleted_at__isnull=True,
        )

        return product, variant

    def get_locked_inventory(self, variant):
        """
        Lock the variant first so concurrent requests cannot race
        while creating or modifying its inventory row.
        """
        locked_variant = (
            ProductVariant.objects
            .select_for_update()
            .get(pk=variant.pk)
        )

        inventory, _ = Inventory.objects.get_or_create(
            variant=locked_variant,
        )

        inventory = (
            Inventory.objects
            .select_for_update()
            .get(variant=locked_variant)
        )

        return inventory

    def get(
        self,
        request,
        seller_id,
        public_id,
        variant_public_id,
    ):
        _, variant = self.get_variant(
            request,
            seller_id,
            public_id,
            variant_public_id,
        )

        with transaction.atomic():
            inventory = self.get_locked_inventory(variant)

        serializer = SellerInventorySerializer(inventory)

        return Response(serializer.data)

    def patch(
        self,
        request,
        seller_id,
        public_id,
        variant_public_id,
    ):
        _, variant = self.get_variant(
            request,
            seller_id,
            public_id,
            variant_public_id,
        )

        try:
            with transaction.atomic():
                inventory = self.get_locked_inventory(variant)

                serializer = SellerInventorySerializer(
                    inventory,
                    data=request.data,
                    partial=True,
                )

                serializer.is_valid(raise_exception=True)
                inventory = serializer.save()

        except IntegrityError:
            raise ValidationError({
                "detail": "Inventory settings could not be updated."
            })

        return Response(
            SellerInventorySerializer(inventory).data,
            status=status.HTTP_200_OK,
        )

    def post(
        self,
        request,
        seller_id,
        public_id,
        variant_public_id,
    ):
        _, variant = self.get_variant(
            request,
            seller_id,
            public_id,
            variant_public_id,
        )

        adjustment_serializer = SellerInventoryAdjustmentSerializer(
            data=request.data,
        )
        adjustment_serializer.is_valid(raise_exception=True)

        change_qty = adjustment_serializer.validated_data["change_qty"]
        reason = adjustment_serializer.validated_data["reason"]
        note = adjustment_serializer.validated_data.get("note", "")

        try:
            with transaction.atomic():
                inventory = self.get_locked_inventory(variant)

                new_quantity = (
                    inventory.quantity_on_hand + change_qty
                )

                if new_quantity < 0:
                    raise ValidationError({
                        "change_qty": (
                            "Stock adjustment cannot make physical "
                            "stock negative."
                        )
                    })

                if (
                    not inventory.allow_backorder
                    and inventory.quantity_reserved > new_quantity
                ):
                    raise ValidationError({
                        "change_qty": (
                            "Physical stock cannot be reduced below "
                            "the currently reserved quantity."
                        )
                    })

                inventory.quantity_on_hand = new_quantity
                inventory.save(
                    update_fields=[
                        "quantity_on_hand",
                        "updated_at",
                    ]
                )

                InventoryMovement.objects.create(
                    variant=variant,
                    change_qty=change_qty,
                    on_hand_after=new_quantity,
                    reason=reason,
                    note=note,
                    created_by=request.user,
                )

        except IntegrityError:
            raise ValidationError({
                "detail": "Stock adjustment could not be completed."
            })

        return Response(
            {
                "message": "Inventory adjusted successfully.",
                "inventory": SellerInventorySerializer(
                    inventory
                ).data,
            },
            status=status.HTTP_200_OK,
        )


# ----------------------------------------------------------------------------
# Seller inventory movement history
# ----------------------------------------------------------------------------



# ----------------------------------------------------------------------------
# Seller inventory movement history
# ----------------------------------------------------------------------------


class SellerInventoryMovementPagination(LimitOffsetPagination):
    default_limit = 20
    max_limit = 100


class SellerInventoryMovementListView(APIView):
    permission_classes = [CanManageSellerInventory]
    pagination_class = SellerInventoryMovementPagination

    def get(self, request, seller_id, public_id, variant_public_id):
        # Only active sellers can access inventory history.
        seller = get_object_or_404(
            Seller,
            pk=seller_id,
            status=Seller.Status.ACTIVE,
        )

        # Find the product belonging to this seller.
        product = get_object_or_404(
            Product,
            seller=seller,
            public_id=public_id,
            deleted_at__isnull=True,
        )

        # Check seller membership and inventory permissions.
        self.check_object_permissions(request, product)

        # Find the requested variant belonging to this product.
        variant = get_object_or_404(
            ProductVariant,
            product=product,
            public_id=variant_public_id,
            deleted_at__isnull=True,
        )

        # Retrieve movements for this variant only.
        movements = (
            InventoryMovement.objects
            .filter(variant=variant)
            .select_related("created_by")
            .order_by("-created_at", "-pk")
        )

        # Initialize pagination.
        paginator = self.pagination_class()

        page = paginator.paginate_queryset(
            movements,
            request,
            view=self,
        )

        serializer = SellerInventoryMovementSerializer(
            page,
            many=True,
        )

        return paginator.get_paginated_response(serializer.data)
