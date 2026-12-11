"""Address-book rules: ownership, default shipping/billing, soft delete.

Every write runs inside transaction.atomic() and first locks the owner's user row with
select_for_update(). That serialises all address changes of ONE user (also the very first address,
when there is no address row yet to lock), so the partial unique indexes
uq_addresses_default_ship / uq_addresses_default_bill can never fail under concurrency.
Other users are never blocked.
"""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers

from .models import Address

User = get_user_model()

FLAGS = {"shipping": "is_default_shipping", "billing": "is_default_billing"}
ELIGIBLE_TYPES = {"shipping": ("shipping", "both"), "billing": ("billing", "both")}


def live_addresses(user):
    """The ONLY queryset views use: the caller's own, not deleted. Anything else is a 404."""
    return Address.objects.filter(user=user, deleted_at__isnull=True)


def _lock_user(user):
    User.objects.select_for_update().get(pk=user.pk)


def reconcile_defaults(user):
    """Make the defaults sensible after any change:
    - a default whose address_type no longer allows it is cleared;
    - a kind with no default gets the most recently created eligible address (so the first address
      becomes both defaults, deleting a default promotes the newest remaining one).
    Must be called inside the transaction that holds the user lock.
    """
    for kind, flag in FLAGS.items():
        addresses = live_addresses(user)
        current = addresses.filter(**{flag: True}).first()
        if current is not None and current.address_type not in ELIGIBLE_TYPES[kind]:
            addresses.filter(pk=current.pk).update(**{flag: False})
            current = None
        if current is None:
            candidate = addresses.filter(address_type__in=ELIGIBLE_TYPES[kind]).order_by("-created_at", "-id").first()
            if candidate is not None:
                addresses.filter(pk=candidate.pk).update(**{flag: True})


def create_address(user, data):
    with transaction.atomic():
        _lock_user(user)
        address = Address.objects.create(user=user, **data)
        reconcile_defaults(user)
    address.refresh_from_db()
    return address


def update_address(address, data):
    with transaction.atomic():
        _lock_user(address.user)
        address = get_object_or_404(live_addresses(address.user).select_for_update(), pk=address.pk)
        for field, value in data.items():
            setattr(address, field, value)
        address.save()
        reconcile_defaults(address.user)
    address.refresh_from_db()
    return address


def soft_delete_address(address):
    with transaction.atomic():
        _lock_user(address.user)
        address = get_object_or_404(live_addresses(address.user).select_for_update(), pk=address.pk)
        address.deleted_at = timezone.now()
        address.is_default_shipping = False
        address.is_default_billing = False
        address.save()
        reconcile_defaults(address.user)


def set_default(address, kind):
    """kind is "shipping" or "billing"."""
    flag = FLAGS[kind]
    with transaction.atomic():
        _lock_user(address.user)
        address = get_object_or_404(live_addresses(address.user).select_for_update(), pk=address.pk)
        if address.address_type not in ELIGIBLE_TYPES[kind]:
            raise serializers.ValidationError(
                {"address_type": [f"This address is for {address.address_type} only. Change its type to use it as the default {kind} address."]}
            )
        live_addresses(address.user).filter(**{flag: True}).exclude(pk=address.pk).update(**{flag: False})  # clear first: unique index
        live_addresses(address.user).filter(pk=address.pk).update(**{flag: True})
    address.refresh_from_db()
    return address
