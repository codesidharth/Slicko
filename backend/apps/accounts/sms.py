"""SMS provider abstraction. Pick the provider with settings.SMS_PROVIDER (a dotted path).

To plug in a real service later, subclass SmsProvider, implement send(), and set
SMS_PROVIDER=path.to.YourProvider in .env. Nothing else in the code changes.
"""
from django.conf import settings
from django.utils.module_loading import import_string


class SmsProvider:
    def send(self, phone, message):
        """Deliver `message` to `phone` (E.164). Raise any exception if delivery fails."""
        raise NotImplementedError


class ConsoleSmsProvider(SmsProvider):
    """Development provider: prints the SMS in the terminal that runs `manage.py runserver`."""

    def send(self, phone, message):
        print(f"\n[SMS -> {phone}] {message}\n", flush=True)


def get_sms_provider():
    return import_string(settings.SMS_PROVIDER)()
