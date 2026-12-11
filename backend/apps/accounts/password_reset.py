"""Forgot / reset password. Only a SHA-256 hash of the emailed token is stored."""
import hashlib
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import PasswordResetToken
from .services import revoke_all_sessions

User = get_user_model()
log = logging.getLogger(__name__)

TOKEN_TTL = timedelta(hours=1)
FORGOT_OK = {"detail": "If an account exists for that email, we have sent a link to reset the password."}
INVALID_TOKEN = {"detail": "This reset link is invalid or has expired. Please request a new one."}


def hash_token(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def reset_link(raw):
    return f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={raw}"


def request_reset(email):
    """Always does the same visible work. Sends mail only for an active account with that email."""
    raw = secrets.token_urlsafe(32)
    digest = hash_token(raw)  # computed for unknown emails too
    user = User.objects.filter(email__iexact=email.strip(), is_active=True, deleted_at__isnull=True).first()
    if user is None:
        return
    now = timezone.now()
    with transaction.atomic():
        # older unused links stop working
        PasswordResetToken.objects.filter(user=user, used_at__isnull=True, expires_at__gt=now).update(expires_at=now)
        PasswordResetToken.objects.create(user=user, token_hash=digest, expires_at=now + TOKEN_TTL)
    try:
        send_mail(
            "Reset your SLICKO password",
            f"Hi {user.first_name or 'there'},\n\n"
            f"Use this link to choose a new password (valid for 1 hour, works once):\n{reset_link(raw)}\n\n"
            "If you did not ask for this, you can ignore this email.",
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
        )
    except Exception:
        log.exception("Could not send password reset email")  # never reveal this to the caller


def find_valid_token(raw):
    """Locks and returns the usable token row, or None (unknown, used, expired, or inactive user)."""
    token = (PasswordResetToken.objects.select_for_update().select_related("user")
             .filter(token_hash=hash_token(raw), used_at__isnull=True, expires_at__gt=timezone.now()).first())
    if token is None or not token.user.is_active or token.user.deleted_at is not None:
        return None
    return token


def finish_reset(token, new_password):
    now = timezone.now()
    user = token.user
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    token.used_at = now
    token.save(update_fields=["used_at"])
    PasswordResetToken.objects.filter(user=user, used_at__isnull=True).update(expires_at=now)
    revoke_all_sessions(user)
