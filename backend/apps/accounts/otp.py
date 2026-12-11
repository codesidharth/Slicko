"""Phone OTP (sign up / log in).

Rules: 6-digit code from `secrets`, stored only as an HMAC-SHA256 (keyed with SECRET_KEY and bound to
phone + purpose), valid 5 minutes, max 5 wrong attempts per code, 60 s between sends for the same
phone + purpose, only the LATEST code can be used, and a code works once.

Login for a phone with no usable account behaves exactly like a real one (same 200, same 60 s gap,
same attempt counting) but sends no SMS: it stores a decoy code nobody ever receives.
"""
import hashlib
import hmac
import logging
import math
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import APIException

from .models import OtpVerification
from .sms import get_sms_provider

User = get_user_model()
log = logging.getLogger(__name__)

CODE_LENGTH = 6
CODE_TTL = timedelta(minutes=5)
MAX_ATTEMPTS = 5
RESEND_GAP_SECONDS = 60

SEND_OK = {
    "detail": "If this number can receive a code, we have sent one.",
    "expires_in": int(CODE_TTL.total_seconds()),
    "resend_in": RESEND_GAP_SECONDS,
}
MSG_EXPIRED = "This code has expired or is no longer valid. Request a new one."
MSG_LOCKED = "Too many incorrect attempts. Request a new code."


class OtpRateLimited(Exception):
    """Too soon after the last send. The view turns it into a 429 with an integer retry_after."""

    def __init__(self, wait):
        self.wait = wait
        super().__init__(wait)


class SmsUnavailable(APIException):
    status_code = 503
    default_detail = "We could not send the code right now. Please try again in a moment."


def generate_code():
    return f"{secrets.randbelow(10 ** CODE_LENGTH):0{CODE_LENGTH}d}"


def hash_code(phone, purpose, code):
    message = f"{purpose}:{phone}:{code}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def _latest(phone, purpose):
    return (OtpVerification.objects.filter(target=phone, purpose=purpose, channel="sms")
            .order_by("-created_at", "-id"))


def _active_user_by_phone(phone):
    return User.objects.filter(phone=phone, is_active=True, deleted_at__isnull=True).first()


def send_code(phone, purpose):
    now = timezone.now()
    with transaction.atomic():
        # One send per phone+purpose at a time, even when there is no OTP row yet to lock.
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [f"otp:{purpose}:{phone}"])

        if purpose == "signup" and User.objects.filter(phone=phone).exists():
            raise serializers.ValidationError({"phone": ["An account with this phone number already exists."]})

        latest = _latest(phone, purpose).first()
        if latest is not None:
            wait = RESEND_GAP_SECONDS - (now - latest.created_at).total_seconds()
            if wait > 0:
                raise OtpRateLimited(math.ceil(wait))

        user = _active_user_by_phone(phone) if purpose == "login" else None
        code = generate_code()
        row = OtpVerification.objects.create(
            user=user, target=phone, channel="sms", purpose=purpose,
            code_hash=hash_code(phone, purpose, code), expires_at=now + CODE_TTL,
        )
        deliver = purpose == "signup" or user is not None

    if deliver:
        try:
            get_sms_provider().send(phone, f"Your SLICKO verification code is {code}. It expires in 5 minutes. Do not share it.")
        except Exception:
            log.exception("SMS delivery failed")
            row.delete()  # let the user retry immediately
            raise SmsUnavailable()
    return dict(SEND_OK)


def verify_code(phone, purpose, code):
    """Return the user for a correct code; raise a 400 otherwise. Wrong attempts are COMMITTED."""
    now = timezone.now()
    failure = None
    user = None
    with transaction.atomic():
        row = _latest(phone, purpose).select_for_update().first()
        if row is None or row.consumed_at is not None or row.expires_at <= now:
            failure = {"code": [MSG_EXPIRED]}
        elif row.attempts >= MAX_ATTEMPTS:
            failure = {"code": [MSG_LOCKED]}
        else:
            matches = hmac.compare_digest(hash_code(phone, purpose, code), row.code_hash)
            if matches and purpose == "login":
                user = _active_user_by_phone(phone)
                matches = user is not None and row.user_id == user.id  # decoy rows never log anyone in
            if not matches:
                row.attempts += 1
                row.save(update_fields=["attempts"])
                left = MAX_ATTEMPTS - row.attempts
                failure = {"code": [MSG_LOCKED if left <= 0 else f"Incorrect code. {left} attempt{'s' if left != 1 else ''} left."]}
            elif purpose == "signup":
                try:
                    with transaction.atomic():
                        if User.objects.filter(phone=phone).exists():
                            raise IntegrityError
                        user = User.objects.create_user(phone=phone, phone_verified_at=now)
                except IntegrityError:
                    failure = {"phone": ["An account with this phone number already exists."]}
            if failure is None:
                row.consumed_at = now
                row.user = user
                row.save(update_fields=["consumed_at", "user"])
                if purpose == "login":
                    user.last_login = now
                    if user.phone_verified_at is None:
                        user.phone_verified_at = now
                    user.save(update_fields=["last_login", "phone_verified_at", "updated_at"])
    if failure is not None:
        raise serializers.ValidationError(failure)  # raised OUTSIDE the transaction so the attempt counter is kept
    return user
