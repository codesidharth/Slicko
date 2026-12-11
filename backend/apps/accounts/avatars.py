"""Avatar storage helpers.

The `users.avatar_url` column holds the storage-relative path ("avatars/<public_id>/<random>.png"),
so the files can move to another domain or bucket later. API responses turn it into an absolute URL.
Values that already start with http(s):// (e.g. a future social-login picture) are passed through.
"""
import uuid

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

AVATAR_DIR = "avatars"
MAX_AVATAR_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}  # Pillow format -> file extension


def _is_external(value):
    return value.startswith(("http://", "https://"))


def avatar_public_url(value, request=None):
    """Absolute URL for the stored value (relative URL if there is no request to build it from)."""
    if not value:
        return None
    if _is_external(value):
        return value
    url = default_storage.url(value)
    return request.build_absolute_uri(url) if request is not None else url


def store_avatar(user, uploaded):
    """Save a validated upload under MEDIA_ROOT/avatars/<public_id>/ and return its storage name.

    The file name is random and the extension comes from the format Pillow detected,
    never from the name the client sent.
    """
    extension = ALLOWED_FORMATS[uploaded.image.format]
    uploaded.seek(0)
    name = f"{AVATAR_DIR}/{user.public_id}/{uuid.uuid4().hex}.{extension}"
    return default_storage.save(name, ContentFile(uploaded.read()))


def remove_avatar(value):
    """Delete a stored avatar file. Only touches files we created (avatars/...)."""
    if value and not _is_external(value) and value.startswith(f"{AVATAR_DIR}/"):
        default_storage.delete(value)
