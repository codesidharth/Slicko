"""Seed the platform-owned seller ("SLICKO") that first-party products belong to.

Idempotent: running it twice (or on a database that already has the row) never creates a duplicate.
Reversible: the reverse step removes only that row, and only if nothing depends on it.
"""
from django.db import migrations

PLATFORM_SLUG = "slicko"


def seed_platform_seller(apps, schema_editor):
    Seller = apps.get_model("accounts", "Seller")
    db = schema_editor.connection.alias if schema_editor else "default"
    Seller.objects.using(db).get_or_create(
        slug=PLATFORM_SLUG,
        defaults={
            "business_name": "SLICKO",
            "display_name": "SLICKO",
            "is_platform_owned": True,
            "status": "active",
        },
    )


def remove_platform_seller(apps, schema_editor):
    Seller = apps.get_model("accounts", "Seller")
    db = schema_editor.connection.alias if schema_editor else "default"
    seller = Seller.objects.using(db).filter(slug=PLATFORM_SLUG, is_platform_owned=True).first()
    if seller is None:
        return
    # Leave the row alone if any model known at this point in history still points at it.
    for relation in Seller._meta.related_objects:
        dependents = relation.related_model._default_manager.using(db).filter(**{relation.field.name: seller})
        if dependents.exists():
            return
    seller.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_platform_seller, remove_platform_seller),
    ]
