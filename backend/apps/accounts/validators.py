"""Shared input rules (phone, pincode, GSTIN, GST state code). The frontend mirrors these in lib/validation.ts."""
import re

from rest_framework import serializers

E164 = re.compile(r"^\+[1-9]\d{7,14}$")  # e.g. +919876543210
INDIAN_MOBILE = re.compile(r"^[6-9]\d{9}$")  # 10 digits, starts with 6-9
POSTAL_CODE = re.compile(r"^[1-9]\d{5}$")  # Indian PIN: 6 digits, first digit 1-9
GSTIN = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")  # 15 characters
GST_STATE_CODES = frozenset({f"{n:02d}" for n in range(1, 39)} | {"97", "99"})


def normalize_phone(value):
    """E.164 as-is, or a 10-digit Indian mobile number (starts 6-9) turned into +91XXXXXXXXXX."""
    cleaned = re.sub(r"[\s\-]", "", value or "")
    if INDIAN_MOBILE.match(cleaned):
        return f"+91{cleaned}"
    if E164.match(cleaned):
        return cleaned
    raise serializers.ValidationError(
        "Enter a valid phone number: +country code and number (e.g. +919876543210) or a 10-digit Indian mobile number."
    )
