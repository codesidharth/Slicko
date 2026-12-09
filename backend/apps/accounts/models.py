"""Module 1 models: users, OTPs, password reset, sessions, addresses, sellers.

Every model mirrors backend/slicko_schema.sql. Table names are set with db_table.
"""
import uuid

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser
from .fields import CIEmailField
from django.db import models
from django.db.models import F, Q

from .managers import UserManager


class User(AbstractBaseUser):
    class Role(models.TextChoices):
        CUSTOMER = "customer", "Customer"
        SELLER = "seller", "Seller"
        STAFF = "staff", "Staff"
        ADMIN = "admin", "Admin"

    class Gender(models.TextChoices):
        MALE = "male", "Male"
        FEMALE = "female", "Female"
        OTHER = "other", "Other"
        UNDISCLOSED = "undisclosed", "Undisclosed"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    email = CIEmailField(unique=True, null=True, blank=True)
    phone = models.CharField(max_length=15, unique=True, null=True, blank=True)  # E.164
    # AbstractBaseUser.password is stored in the schema column "password_hash"
    password = models.CharField("password", max_length=255, db_column="password_hash", blank=True, null=True)
    first_name = models.CharField(max_length=100, blank=True, default="")
    last_name = models.CharField(max_length=100, blank=True, default="")
    avatar_url = models.TextField(null=True, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=20, choices=Gender.choices, null=True, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    is_active = models.BooleanField(default=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    phone_verified_at = models.DateTimeField(null=True, blank=True)
    last_login = models.DateTimeField("last login", db_column="last_login_at", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "users"
        constraints = [
            models.CheckConstraint(condition=Q(gender__in=["male", "female", "other", "undisclosed"]) | Q(gender__isnull=True), name="users_gender_check"),
            models.CheckConstraint(condition=Q(role__in=["customer", "seller", "staff", "admin"]), name="users_role_check"),
            models.CheckConstraint(condition=Q(email__isnull=False) | Q(phone__isnull=False), name="users_contact_required"),
        ]

    def __str__(self):
        return self.email or self.phone or str(self.public_id)

    # --- helpers the Django admin and permission classes rely on ---
    @property
    def is_staff(self):
        return self.role in (self.Role.STAFF, self.Role.ADMIN)

    @property
    def is_superuser(self):
        return self.role == self.Role.ADMIN

    def has_perm(self, perm, obj=None):
        return self.is_active and self.is_superuser

    def has_module_perms(self, app_label):
        return self.is_active and self.is_superuser

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()


class OtpVerification(models.Model):
    class Channel(models.TextChoices):
        SMS = "sms", "SMS"
        EMAIL = "email", "Email"

    class Purpose(models.TextChoices):
        SIGNUP = "signup", "Signup"
        LOGIN = "login", "Login"
        PASSWORD_RESET = "password_reset", "Password reset"
        PHONE_CHANGE = "phone_change", "Phone change"
        EMAIL_CHANGE = "email_change", "Email change"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="otps")
    target = models.CharField(max_length=255)
    channel = models.CharField(max_length=10, choices=Channel.choices)
    purpose = models.CharField(max_length=20, choices=Purpose.choices)
    code_hash = models.CharField(max_length=255)
    attempts = models.SmallIntegerField(default=0)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "otp_verifications"
        indexes = [models.Index(F("target"), F("purpose"), F("created_at").desc(), name="idx_otp_target")]
        constraints = [
            models.CheckConstraint(condition=Q(channel__in=["sms", "email"]), name="otp_channel_check"),
            models.CheckConstraint(condition=Q(purpose__in=["signup", "login", "password_reset", "phone_change", "email_change"]), name="otp_purpose_check"),
        ]


class PasswordResetToken(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="password_reset_tokens")
    token_hash = models.CharField(max_length=255, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "password_reset_tokens"


class AuthSession(models.Model):
    """One row per JWT refresh token, so a session can be revoked."""

    class Platform(models.TextChoices):
        WEB = "web", "Web"
        ANDROID = "android", "Android"
        IOS = "ios", "iOS"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="auth_sessions")
    jti = models.CharField(max_length=64, unique=True)
    device_name = models.CharField(max_length=150, null=True, blank=True)
    platform = models.CharField(max_length=10, choices=Platform.choices, null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "auth_sessions"
        indexes = [models.Index(fields=["user"], condition=Q(revoked_at__isnull=True), name="idx_auth_sessions_user")]
        constraints = [
            models.CheckConstraint(condition=Q(platform__in=["web", "android", "ios"]) | Q(platform__isnull=True), name="auth_sessions_platform_check"),
        ]


class Address(models.Model):
    class AddressType(models.TextChoices):
        SHIPPING = "shipping", "Shipping"
        BILLING = "billing", "Billing"
        BOTH = "both", "Both"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="addresses")
    label = models.CharField(max_length=50, null=True, blank=True)  # Home / Office
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=15)
    line1 = models.CharField(max_length=255)
    line2 = models.CharField(max_length=255, null=True, blank=True)
    landmark = models.CharField(max_length=255, null=True, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    state_code = models.CharField(max_length=2)  # GST state code, e.g. 29 = Karnataka
    postal_code = models.CharField(max_length=10)
    country_code = models.CharField(max_length=2, default="IN")
    address_type = models.CharField(max_length=10, choices=AddressType.choices, default=AddressType.BOTH)
    is_default_shipping = models.BooleanField(default=False)
    is_default_billing = models.BooleanField(default=False)
    delivery_instructions = models.TextField(null=True, blank=True)
    gstin = models.CharField(max_length=15, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "addresses"
        indexes = [models.Index(fields=["user"], condition=Q(deleted_at__isnull=True), name="idx_addresses_user")]
        constraints = [
            models.CheckConstraint(condition=Q(address_type__in=["shipping", "billing", "both"]), name="addresses_type_check"),
            models.UniqueConstraint(fields=["user"], condition=Q(is_default_shipping=True, deleted_at__isnull=True), name="uq_addresses_default_ship"),
            models.UniqueConstraint(fields=["user"], condition=Q(is_default_billing=True, deleted_at__isnull=True), name="uq_addresses_default_bill"),
        ]


class Seller(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        CLOSED = "closed", "Closed"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner_user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="owned_sellers")
    business_name = models.CharField(max_length=200)
    display_name = models.CharField(max_length=200)
    slug = models.CharField(max_length=220, unique=True)
    gstin = models.CharField(max_length=15, unique=True, null=True, blank=True)
    pan = models.CharField(max_length=10, null=True, blank=True)
    state_code = models.CharField(max_length=2, null=True, blank=True)  # origin state: IGST vs CGST/SGST
    support_email = CIEmailField(null=True, blank=True)
    support_phone = models.CharField(max_length=15, null=True, blank=True)
    pickup_address = models.JSONField(null=True, blank=True)
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    is_platform_owned = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "sellers"
        constraints = [
            models.CheckConstraint(condition=Q(commission_rate__gte=0, commission_rate__lte=100), name="sellers_commission_check"),
            models.CheckConstraint(condition=Q(status__in=["pending", "active", "suspended", "closed"]), name="sellers_status_check"),
            models.CheckConstraint(condition=Q(is_platform_owned=True) | Q(owner_user__isnull=False), name="sellers_owner_required"),
        ]

    def __str__(self):
        return self.display_name


class SellerMember(models.Model):
    class MemberRole(models.TextChoices):
        OWNER = "owner", "Owner"
        MANAGER = "manager", "Manager"
        STAFF = "staff", "Staff"

    pk = models.CompositePrimaryKey("seller", "user")
    seller = models.ForeignKey(Seller, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="seller_memberships")
    member_role = models.CharField(max_length=20, choices=MemberRole.choices, default=MemberRole.STAFF)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "seller_members"
        constraints = [
            models.CheckConstraint(condition=Q(member_role__in=["owner", "manager", "staff"]), name="seller_members_role_check"),
        ]
