from django.contrib.auth.models import BaseUserManager


class UserManager(BaseUserManager):
    """Manager for the custom User. A user needs an email or a phone (or both)."""

    use_in_migrations = True

    def _create_user(self, email, phone, password, **extra_fields):
        if not email and not phone:
            raise ValueError("A user must have an email or a phone number.")
        if email:
            email = self.normalize_email(email)
        user = self.model(email=email or None, phone=phone or None, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()  # OTP-only account
        user.save(using=self._db)
        return user

    def create_user(self, email=None, phone=None, password=None, **extra_fields):
        extra_fields.setdefault("role", "customer")
        return self._create_user(email, phone, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields["role"] = "admin"
        return self._create_user(email, None, password, **extra_fields)
