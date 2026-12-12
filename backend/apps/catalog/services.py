"""Domain services for catalog ratings and inventory availability."""
from decimal import Decimal

from django.db.models import Avg, Count

from .models import Product, Review


def recalculate_product_rating(product):
    """Refresh denormalized rating fields using published reviews only."""
    product_id = product.pk if isinstance(product, Product) else product
    aggregate = Review.objects.filter(product_id=product_id, status=Review.Status.PUBLISHED).aggregate(
        average=Avg("rating"), total=Count("id")
    )
    Product.objects.filter(pk=product_id).update(
        avg_rating=Decimal(str(aggregate["average"] or 0)).quantize(Decimal("0.01")),
        rating_count=aggregate["total"],
    )
    return aggregate


def inventory_availability(inventory):
    """Return (available_quantity, stock_status, in_stock)."""
    available = max(0, inventory.quantity_on_hand - inventory.quantity_reserved)
    if inventory.allow_backorder:
        return available, "in_stock", True
    if available <= 0:
        return 0, "out_of_stock", False
    if available <= inventory.low_stock_threshold:
        return available, "low_stock", True
    return available, "in_stock", True


def stock_status_for_variant(variant):
    try:
        inventory = variant.inventory
    except Exception:
        return "out_of_stock", 0, False
    available, status, in_stock = inventory_availability(inventory)
    return status, available, in_stock
