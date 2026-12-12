
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field

from .addresses import create_address, update_address
from .models import Address
from .services import has_password
from .validators import E164, GSTIN, GST_STATE_CODES, POSTAL_CODE, normalize_phone
from .avatars import ALLOWED_FORMATS, MAX_AVATAR_BYTES, avatar_public_url, remove_avatar, store_avatar

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """What the frontend is allowed to see about a user (never the password)."""

    id = serializers.UUIDField(source="public_id", read_only=True)
    avatar_url = serializers.SerializerMethodField()
    has_password = serializers.SerializerMethodField()

    def get_avatar_url(self, obj):
        # Pass context={"request": request} to get an absolute URL.
        return avatar_public_url(obj.avatar_url, self.context.get("request"))

    @extend_schema_field(serializers.BooleanField())
    def get_has_password(self, obj):
        return has_password(obj)  # False for phone/OTP-only accounts

    class Meta:
        model = User
        fields = [
            "id", "email", "phone", "first_name", "last_name", "avatar_url",
            "date_of_birth", "gender", "role", "email_verified_at",
            "phone_verified_at", "created_at", "has_password",
        ]
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)
    first_name = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    last_name = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=15, required=False, allow_null=True, allow_blank=True, default=None)

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate_phone(self, value):
        if not value:
            return None
        if not E164.match(value):
            raise serializers.ValidationError("Enter the phone number with country code, e.g. +919876543210.")
        if User.objects.filter(phone=value).exists():
            raise serializers.ValidationError("An account with this phone number already exists.")
        return value

    def validate(self, attrs):
        # Runs Django's password rules (length, common passwords, similarity to email/name).
        probe = User(email=attrs["email"], first_name=attrs.get("first_name", ""), last_name=attrs.get("last_name", ""))
        try:
            validate_password(attrs["password"], user=probe)
        except Exception as exc:
            raise serializers.ValidationError({"password": list(getattr(exc, "messages", [str(exc)]))})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(
            email=validated_data["email"],
            phone=validated_data.get("phone"),
            password=validated_data["password"],
            first_name=validated_data.get("first_name", ""),
            last_name=validated_data.get("last_name", ""),
        )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    platform = serializers.ChoiceField(choices=["web", "android", "ios"], required=False, default="web")
    device_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField()


# ----------------------------------------------------------------------------
# Profile edit (PATCH /auth/me/) and account deactivation
# ----------------------------------------------------------------------------
MAX_AGE_YEARS = 120

# Fields the client may see but never change through the profile endpoint. Sending one is a 400.
PROFILE_READ_ONLY_FIELDS = (
    "id", "email", "phone", "role", "avatar_url",
    "email_verified_at", "phone_verified_at", "created_at", "has_password",
)


def years_ago(today, years):
    try:
        return today.replace(year=today.year - years)
    except ValueError:  # 29 February in a non-leap year
        return today.replace(year=today.year - years, day=28)


class AvatarField(serializers.ImageField):
    """JPEG / PNG / WebP only, at most 2 MB, verified with Pillow."""

    default_error_messages = {
        "too_large": "Image must be 2 MB or smaller.",
        "bad_format": "Upload a JPEG, PNG or WebP image.",
    }

    def to_internal_value(self, data):
        if getattr(data, "size", 0) > MAX_AVATAR_BYTES:  # checked before Pillow decodes anything
            self.fail("too_large")
        upload = super().to_internal_value(data)  # Pillow verifies it really is an image
        if upload.image.format not in ALLOWED_FORMATS:
            self.fail("bad_format")
        return upload


class ProfileUpdateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=100, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=100, required=False, allow_blank=True)
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    gender = serializers.ChoiceField(choices=User.Gender.choices, required=False, allow_null=True)
    avatar = AvatarField(required=False, allow_null=True)  # null / empty value removes the avatar

    def to_internal_value(self, data):
        sent = [name for name in PROFILE_READ_ONLY_FIELDS if name in data]
        if sent:
            raise serializers.ValidationError({name: ["This field is read-only."] for name in sent})
        return super().to_internal_value(data)

    def validate_date_of_birth(self, value):
        if value is None:
            return value
        today = timezone.localdate()
        if value > today:
            raise serializers.ValidationError("Date of birth cannot be in the future.")
        if value < years_ago(today, MAX_AGE_YEARS):
            raise serializers.ValidationError(f"Date of birth cannot be more than {MAX_AGE_YEARS} years ago.")
        return value

    def update(self, instance, validated_data):
        old_avatar = instance.avatar_url
        new_avatar = None
        if "avatar" in validated_data:
            upload = validated_data.pop("avatar")
            new_avatar = store_avatar(instance, upload) if upload is not None else None
            instance.avatar_url = new_avatar
        for field, value in validated_data.items():
            setattr(instance, field, value)
        try:
            instance.save()
        except Exception:
            remove_avatar(new_avatar)  # do not leave an orphan file behind
            raise
        if instance.avatar_url != old_avatar:
            remove_avatar(old_avatar)
        return instance


class DeactivateSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=True, trim_whitespace=False)


# ----------------------------------------------------------------------------
# Address book
# ----------------------------------------------------------------------------
OPTIONAL_ADDRESS_TEXT = ("label", "line2", "landmark", "delivery_instructions", "gstin")


class AddressSerializer(serializers.Serializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    label = serializers.CharField(max_length=50, required=False, allow_blank=True, allow_null=True)
    full_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=30)
    line1 = serializers.CharField(max_length=255)
    line2 = serializers.CharField(max_length=255, required=False, allow_blank=True, allow_null=True)
    landmark = serializers.CharField(max_length=255, required=False, allow_blank=True, allow_null=True)
    city = serializers.CharField(max_length=100)
    state = serializers.CharField(max_length=100)
    state_code = serializers.CharField(max_length=2)
    postal_code = serializers.CharField(max_length=10)
    country_code = serializers.ChoiceField(choices=["IN"], required=False, default="IN")
    address_type = serializers.ChoiceField(choices=Address.AddressType.choices, required=False, default="both")
    delivery_instructions = serializers.CharField(max_length=500, required=False, allow_blank=True, allow_null=True)
    gstin = serializers.CharField(max_length=15, required=False, allow_blank=True, allow_null=True)
    # Changed only through the set-default-* endpoints (and automatically on create/delete/type change).
    is_default_shipping = serializers.BooleanField(read_only=True)
    is_default_billing = serializers.BooleanField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    def to_internal_value(self, data):
        attrs = super().to_internal_value(data)
        for name in OPTIONAL_ADDRESS_TEXT:
            if name in attrs and not attrs[name]:
                attrs[name] = None  # blank means "not provided"
        return attrs

    def validate_phone(self, value):
        phone = normalize_phone(value)
        if len(phone) > 15:
            raise serializers.ValidationError("Phone number is too long.")
        return phone

    def validate_postal_code(self, value):
        if not POSTAL_CODE.match(value):
            raise serializers.ValidationError("Enter a valid 6-digit PIN code (cannot start with 0).")
        return value

    def validate_state_code(self, value):
        if value not in GST_STATE_CODES:
            raise serializers.ValidationError("Enter a valid GST state code (01-38, 97 or 99).")
        return value

    def validate_gstin(self, value):
        if not value:
            return None
        value = value.upper()
        if not GSTIN.match(value):
            raise serializers.ValidationError("Enter a valid 15-character GSTIN.")
        return value

    def validate(self, attrs):
        current = self.instance
        state_code = attrs.get("state_code", current.state_code if current else None)
        gstin = attrs.get("gstin", current.gstin if current else None)
        if gstin and state_code and gstin[:2] != state_code:
            field = "gstin" if "gstin" in attrs else "state_code"
            raise serializers.ValidationError({field: [f"The first two digits of the GSTIN must match the state code ({state_code})."]})
        return attrs

    def create(self, validated_data):
        return create_address(self.context["request"].user, validated_data)

    def update(self, instance, validated_data):
        return update_address(instance, validated_data)


# ----------------------------------------------------------------------------
# Passwords
# ----------------------------------------------------------------------------
def validate_new_password(password, user=None):
    """Run Django's password rules (length, common, numeric, similarity to the user's details)."""
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(list(exc.messages))
    return password


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)
    refresh = serializers.CharField(write_only=True)


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class ResetPasswordSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=256)
    new_password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)


# ----------------------------------------------------------------------------
# Phone OTP
# ----------------------------------------------------------------------------
OTP_PURPOSES = ["signup", "login"]


class OtpSendSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=30)
    purpose = serializers.ChoiceField(choices=OTP_PURPOSES)

    def validate_phone(self, value):
        value = "".join(value.split())
        if not E164.match(value):
            raise serializers.ValidationError("Enter the phone number with country code, e.g. +919876543210.")
        return value


class OtpVerifySerializer(OtpSendSerializer):
    code = serializers.RegexField(r"^\d{6}$", error_messages={"invalid": "Enter the 6-digit code."})
    platform = serializers.ChoiceField(choices=["web", "android", "ios"], required=False, default="web")
    device_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
