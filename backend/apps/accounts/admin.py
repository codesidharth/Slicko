from django.contrib import admin

from .models import Address, AuthSession, OtpVerification, PasswordResetToken, Seller, User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("id", "email", "phone", "role", "is_active", "created_at")
    list_filter = ("role", "is_active")
    search_fields = ("email", "phone", "first_name", "last_name")
    readonly_fields = ("public_id", "password", "last_login", "created_at", "updated_at")


admin.site.register([Address, AuthSession, OtpVerification, PasswordResetToken, Seller])  # SellerMember has a composite key: not supported by admin
