"""Token + session helpers shared by the login, refresh and (later) OTP-login views."""
from datetime import datetime, timezone as dt_timezone

from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from .models import AuthSession


def client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def issue_tokens(user, request, platform="web", device_name=""):
    """Create a refresh/access token pair and record the session so it can be revoked."""
    refresh = RefreshToken.for_user(user)
    AuthSession.objects.create(
        user=user,
        jti=str(refresh["jti"]),
        device_name=(device_name or None),
        platform=platform,
        ip_address=client_ip(request) or None,
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:1000] or None,
        expires_at=datetime.fromtimestamp(refresh["exp"], tz=dt_timezone.utc),
    )
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def revoke_session(jti):
    return AuthSession.objects.filter(jti=jti, revoked_at__isnull=True).update(revoked_at=timezone.now())


def revoke_all_sessions(user, except_jti=None):
    """Revoke every live session of `user` (optionally keeping one). Returns how many were revoked."""
    sessions = AuthSession.objects.filter(user=user, revoked_at__isnull=True)
    if except_jti:
        sessions = sessions.exclude(jti=except_jti)
    return sessions.update(revoked_at=timezone.now())


def has_password(user):
    """True if the account can sign in with a password (phone/OTP-only accounts cannot)."""
    return bool(user.password) and user.has_usable_password()
