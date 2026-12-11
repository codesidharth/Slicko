import re
from contextlib import contextmanager
from datetime import timedelta
from unittest import mock

from django.test import override_settings
from django.utils import timezone

from common.api_testing import ApiTestCase

from .models import AuthSession, OtpVerification, User
from .otp import MAX_ATTEMPTS, hash_code
from .sms import ConsoleSmsProvider, SmsProvider, get_sms_provider

SEND = "/api/v1/auth/otp/send/"
VERIFY = "/api/v1/auth/otp/verify/"
PHONE = "+919876543210"
OTHER = "+919812345678"


class FakeSmsProvider(SmsProvider):
    sent = []

    def send(self, phone, message):
        FakeSmsProvider.sent.append((phone, message))


class FailingSmsProvider(SmsProvider):
    def send(self, phone, message):
        raise RuntimeError("gateway down")


@contextmanager
def clock(moment):
    """Freeze django.utils.timezone.now() (also used for created_at / auto_now_add)."""
    with mock.patch("django.utils.timezone.now", return_value=moment):
        yield


@override_settings(SMS_PROVIDER="apps.accounts.test_otp.FakeSmsProvider")
class OtpTestCase(ApiTestCase):
    def setUp(self):
        super().setUp()
        FakeSmsProvider.sent = []
        self.t0 = timezone.now()

    def send(self, purpose="signup", phone=PHONE):
        return self.client.post(SEND, {"phone": phone, "purpose": purpose}, format="json")

    def verify(self, code, purpose="signup", phone=PHONE, **extra):
        return self.client.post(VERIFY, {"phone": phone, "purpose": purpose, "code": code, **extra}, format="json")

    def last_code(self):
        message = FakeSmsProvider.sent[-1][1]
        return re.search(r"\b(\d{6})\b", message).group(1)

    def wrong_code(self):
        return "000000" if self.last_code() != "000000" else "111111"


class SmsProviderTests(ApiTestCase):
    def test_console_provider_prints_to_the_terminal(self):
        with mock.patch("builtins.print") as fake_print:
            ConsoleSmsProvider().send(PHONE, "hello")
        self.assertIn(PHONE, fake_print.call_args[0][0])
        self.assertIn("hello", fake_print.call_args[0][0])

    def test_default_provider_is_the_console_one(self):
        self.assertIsInstance(get_sms_provider(), ConsoleSmsProvider)

    def test_provider_is_chosen_by_setting(self):
        with override_settings(SMS_PROVIDER="apps.accounts.test_otp.FakeSmsProvider"):
            self.assertIsInstance(get_sms_provider(), FakeSmsProvider)

    def test_base_class_is_abstract(self):
        with self.assertRaises(NotImplementedError):
            SmsProvider().send(PHONE, "x")


class OtpSendTests(OtpTestCase):
    def test_signup_send_creates_a_hashed_code_and_sends_one_sms(self):
        r = self.send()
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.data["expires_in"], r.data["resend_in"]), (300, 60))
        self.assertEqual(len(FakeSmsProvider.sent), 1)
        self.assertEqual(FakeSmsProvider.sent[0][0], PHONE)
        code = self.last_code()
        row = OtpVerification.objects.get()
        self.assertEqual((row.target, row.channel, row.purpose, row.attempts), (PHONE, "sms", "signup", 0))
        self.assertIsNone(row.consumed_at)
        self.assertNotEqual(row.code_hash, code)
        self.assertNotIn(code, row.code_hash)
        self.assertEqual(row.code_hash, hash_code(PHONE, "signup", code))  # HMAC, bound to phone + purpose
        self.assertNotEqual(row.code_hash, hash_code(OTHER, "signup", code))
        self.assertAlmostEqual((row.expires_at - row.created_at).total_seconds(), 300, delta=2)

    def test_code_is_six_digits(self):
        for i in range(5):
            with clock(self.t0 + timedelta(minutes=i + 1)):
                self.send()
            self.assertRegex(self.last_code(), r"^\d{6}$")

    def test_phone_must_be_e164_and_purpose_valid(self):
        for phone in ("9876543210", "+0123", "abc", ""):
            self.assertEqual(self.send(phone=phone).status_code, 400, phone)
        r = self.client.post(SEND, {"phone": PHONE, "purpose": "password_reset"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("purpose", r.data)
        self.assertEqual(len(FakeSmsProvider.sent), 0)

    def test_signup_for_an_already_registered_phone_is_a_clear_400(self):
        User.objects.create_user(phone=PHONE)
        r = self.send()
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["phone"], ["An account with this phone number already exists."])
        self.assertEqual(len(FakeSmsProvider.sent), 0)
        self.assertEqual(OtpVerification.objects.count(), 0)

    def test_sixty_second_gap_returns_429_with_retry_after(self):
        with clock(self.t0):
            self.assertEqual(self.send().status_code, 200)
        with clock(self.t0 + timedelta(seconds=20)):
            r = self.send()
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.data["retry_after"], 40)
        self.assertIsInstance(r.data["retry_after"], int)
        self.assertEqual(r["Retry-After"], "40")
        self.assertEqual(len(FakeSmsProvider.sent), 1)
        self.assertEqual(OtpVerification.objects.count(), 1)
        with clock(self.t0 + timedelta(seconds=59.5)):
            self.assertEqual(self.send().data["retry_after"], 1)  # rounds up, never 0
        with clock(self.t0 + timedelta(seconds=60)):
            self.assertEqual(self.send().status_code, 200)
        self.assertEqual(len(FakeSmsProvider.sent), 2)

    def test_gap_is_per_phone_and_per_purpose(self):
        User.objects.create_user(phone=PHONE)
        User.objects.create_user(phone=OTHER)
        with clock(self.t0):
            self.assertEqual(self.send("login", PHONE).status_code, 200)
            self.assertEqual(self.send("login", OTHER).status_code, 200)  # other phone
            self.assertEqual(self.send("signup", "+919000000001").status_code, 200)  # other phone, other purpose
            self.assertEqual(self.send("login", PHONE).status_code, 429)

    def test_only_the_latest_code_is_valid(self):
        with clock(self.t0):
            self.send()
        first = self.last_code()
        with clock(self.t0 + timedelta(seconds=61)):
            self.send()
        second = self.last_code()
        with clock(self.t0 + timedelta(seconds=62)):
            if first != second:
                self.assertEqual(self.verify(first).status_code, 400)
            self.assertEqual(self.verify(second).status_code, 201)

    def test_sms_failure_gives_503_and_lets_the_user_retry_at_once(self):
        with override_settings(SMS_PROVIDER="apps.accounts.test_otp.FailingSmsProvider"), self.assertLogs("apps.accounts.otp", "ERROR"):
            r = self.send()
        self.assertEqual(r.status_code, 503)
        self.assertEqual(OtpVerification.objects.count(), 0)
        self.assertEqual(self.send().status_code, 200)

    def test_send_is_rate_limited_per_ip(self):
        for i in range(10):
            with clock(self.t0 + timedelta(minutes=i)):
                self.assertEqual(self.send(phone=f"+9190000000{i:02d}").status_code, 200)
        self.assertEqual(self.send(phone="+919000000099").status_code, 429)


class OtpLoginProbingTests(OtpTestCase):
    def test_login_send_for_unknown_phone_looks_exactly_like_a_known_one(self):
        User.objects.create_user(phone=PHONE)
        known = self.send("login", PHONE)
        unknown = self.send("login", OTHER)
        self.assertEqual((known.status_code, known.data), (unknown.status_code, unknown.data))
        self.assertEqual(len(FakeSmsProvider.sent), 1)  # nothing sent to the unknown phone
        self.assertEqual(FakeSmsProvider.sent[0][0], PHONE)

    def test_the_resend_gap_also_looks_the_same_for_unknown_phones(self):
        User.objects.create_user(phone=PHONE)
        with clock(self.t0):
            self.send("login", PHONE)
            self.send("login", OTHER)
        with clock(self.t0 + timedelta(seconds=10)):
            known, unknown = self.send("login", PHONE), self.send("login", OTHER)
        self.assertEqual((known.status_code, known.data), (unknown.status_code, unknown.data))
        self.assertEqual(known.status_code, 429)

    def test_login_verify_for_unknown_phone_fails_like_any_wrong_code(self):
        User.objects.create_user(phone=PHONE)
        self.send("login", PHONE)
        self.send("login", OTHER)
        known = self.verify(self.wrong_code(), "login", PHONE)
        unknown = self.verify(self.wrong_code(), "login", OTHER)
        self.assertEqual((known.status_code, known.data), (unknown.status_code, unknown.data))
        self.assertEqual(known.status_code, 400)
        self.assertFalse(User.objects.filter(phone=OTHER).exists())

    def test_login_verify_without_any_send_is_the_same_for_known_and_unknown(self):
        User.objects.create_user(phone=PHONE)
        a = self.verify("123456", "login", PHONE)
        b = self.verify("123456", "login", OTHER)
        self.assertEqual((a.status_code, a.data), (b.status_code, b.data))

    def test_deactivated_account_is_treated_as_unknown(self):
        User.objects.create_user(phone=PHONE, is_active=False)
        r = self.send("login")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(FakeSmsProvider.sent), 0)

    def test_a_decoy_code_can_never_log_anyone_in(self):
        self.send("login", OTHER)  # unknown phone: decoy row
        row = OtpVerification.objects.get()
        guess = "424242"
        row.code_hash = hash_code(OTHER, "login", guess)  # even if the attacker "guesses" the decoy
        row.save()
        r = self.verify(guess, "login", OTHER)
        self.assertEqual(r.status_code, 400)
        User.objects.create_user(phone=OTHER)  # phone registers afterwards: still no login with the old decoy
        self.assertEqual(self.verify(guess, "login", OTHER).status_code, 400)


class OtpVerifyTests(OtpTestCase):
    def test_signup_creates_a_phone_only_verified_user_and_returns_tokens(self):
        self.send()
        r = self.verify(self.last_code(), platform="android", device_name="Pixel 8")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(set(r.data), {"user", "access", "refresh"})
        user = User.objects.get(phone=PHONE)
        self.assertFalse(user.has_usable_password())
        self.assertIsNone(user.email)
        self.assertEqual(user.role, "customer")
        self.assertIsNotNone(user.phone_verified_at)
        self.assertEqual(r.data["user"]["phone"], PHONE)
        self.assertEqual(r.data["user"]["role"], "customer")
        session = AuthSession.objects.get(user=user)
        self.assertEqual((session.platform, session.device_name), ("android", "Pixel 8"))
        me = self.client.get("/api/v1/auth/me/", HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(self.client.post("/api/v1/auth/token/refresh/", {"refresh": r.data["refresh"]}, format="json").status_code, 200)

    def test_login_verify_logs_in_the_existing_user(self):
        user = User.objects.create_user(phone=PHONE)
        self.send("login")
        r = self.verify(self.last_code(), "login")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["user"]["id"], str(user.public_id))
        user.refresh_from_db()
        self.assertIsNotNone(user.last_login)
        self.assertIsNotNone(user.phone_verified_at)
        self.assertEqual(AuthSession.objects.filter(user=user).count(), 1)

    def test_login_keeps_an_existing_verified_timestamp(self):
        earlier = timezone.now() - timedelta(days=30)
        user = User.objects.create_user(phone=PHONE, phone_verified_at=earlier)
        self.send("login")
        self.verify(self.last_code(), "login")
        user.refresh_from_db()
        self.assertEqual(user.phone_verified_at, earlier)

    def test_login_works_for_an_email_account_that_has_a_phone(self):
        user = User.objects.create_user(email="a@example.com", phone=PHONE, password="Tr1cky-Horse-Battery")
        self.send("login")
        r = self.verify(self.last_code(), "login")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["user"]["email"], "a@example.com")
        user.refresh_from_db()
        self.assertTrue(user.check_password("Tr1cky-Horse-Battery"))  # password untouched

    def test_a_code_works_only_once(self):
        self.send()
        code = self.last_code()
        self.assertEqual(self.verify(code).status_code, 201)
        row = OtpVerification.objects.get()
        self.assertIsNotNone(row.consumed_at)
        again = self.verify(code)
        self.assertEqual(again.status_code, 400)
        self.assertEqual(User.objects.filter(phone=PHONE).count(), 1)

    def test_login_code_is_single_use_too(self):
        User.objects.create_user(phone=PHONE)
        self.send("login")
        code = self.last_code()
        self.assertEqual(self.verify(code, "login").status_code, 200)
        self.assertEqual(self.verify(code, "login").status_code, 400)
        self.assertEqual(AuthSession.objects.count(), 1)

    def test_code_expires_after_five_minutes(self):
        with clock(self.t0):
            self.send()
        code = self.last_code()
        with clock(self.t0 + timedelta(minutes=5, seconds=1)):
            r = self.verify(code)
        self.assertEqual(r.status_code, 400)
        self.assertIn("expired", r.data["code"][0])
        self.assertFalse(User.objects.filter(phone=PHONE).exists())

    def test_code_is_still_valid_just_before_expiry(self):
        with clock(self.t0):
            self.send()
        with clock(self.t0 + timedelta(minutes=4, seconds=59)):
            self.assertEqual(self.verify(self.last_code()).status_code, 201)

    def test_wrong_attempts_are_counted_and_reported(self):
        self.send()
        for expected_left in (4, 3, 2, 1):
            r = self.verify(self.wrong_code())
            self.assertEqual(r.status_code, 400)
            self.assertIn(f"{expected_left} attempt", r.data["code"][0])
        self.assertEqual(OtpVerification.objects.get().attempts, 4)  # counter survived the 400s

    def test_after_five_wrong_attempts_the_code_is_dead_even_if_correct(self):
        self.send()
        code = self.last_code()
        for _ in range(MAX_ATTEMPTS):
            self.verify(self.wrong_code())
        r = self.verify(code)
        self.assertEqual(r.status_code, 400)
        self.assertIn("Too many", r.data["code"][0])
        self.assertEqual(OtpVerification.objects.get().attempts, MAX_ATTEMPTS)
        self.assertFalse(User.objects.filter(phone=PHONE).exists())

    def test_fifth_wrong_attempt_already_says_request_a_new_code(self):
        self.send()
        for _ in range(MAX_ATTEMPTS - 1):
            self.verify(self.wrong_code())
        self.assertIn("Too many", self.verify(self.wrong_code()).data["code"][0])

    def test_a_dead_code_is_replaced_by_requesting_a_new_one(self):
        with clock(self.t0):
            self.send()
            for _ in range(MAX_ATTEMPTS):
                self.verify(self.wrong_code())
        with clock(self.t0 + timedelta(seconds=61)):
            self.send()
            self.assertEqual(self.verify(self.last_code()).status_code, 201)

    def test_attempts_do_not_leak_between_phones_or_purposes(self):
        User.objects.create_user(phone=OTHER)
        self.send("signup", PHONE)
        self.send("login", OTHER)
        for _ in range(MAX_ATTEMPTS):
            self.verify(self.wrong_code(), "signup", PHONE)
        self.assertEqual(self.verify(self.last_code(), "login", OTHER).status_code, 200)

    def test_a_code_cannot_be_used_for_another_phone_or_purpose(self):
        User.objects.create_user(phone=OTHER)
        self.send("signup", PHONE)
        code = self.last_code()
        self.assertEqual(self.verify(code, "signup", OTHER).status_code, 400)
        self.assertEqual(self.verify(code, "login", PHONE).status_code, 400)

    def test_verify_without_a_prior_send(self):
        r = self.verify("123456")
        self.assertEqual(r.status_code, 400)
        self.assertIn("expired", r.data["code"][0])

    def test_code_format_is_validated_without_burning_an_attempt(self):
        self.send()
        for bad in ("12345", "1234567", "abcdef", "12 456", ""):
            r = self.verify(bad)
            self.assertEqual(r.status_code, 400, bad)
            self.assertIn("code", r.data)
        self.assertEqual(OtpVerification.objects.get().attempts, 0)

    def test_signup_verify_fails_if_the_phone_registered_in_the_meantime(self):
        self.send()
        code = self.last_code()
        User.objects.create_user(phone=PHONE)
        r = self.verify(code)
        self.assertEqual(r.status_code, 400)
        self.assertIn("phone", r.data)
        self.assertEqual(User.objects.filter(phone=PHONE).count(), 1)
        self.assertEqual(AuthSession.objects.count(), 0)

    def test_login_verify_fails_if_the_account_was_deactivated_after_the_send(self):
        user = User.objects.create_user(phone=PHONE)
        self.send("login")
        code = self.last_code()
        User.objects.filter(pk=user.pk).update(is_active=False)
        self.assertEqual(self.verify(code, "login").status_code, 400)
        self.assertEqual(AuthSession.objects.count(), 0)

    def test_the_code_is_never_stored_in_clear_text(self):
        self.send()
        code = self.last_code()
        self.verify(self.wrong_code())
        for row in OtpVerification.objects.all():
            self.assertNotIn(code, f"{row.code_hash}{row.target}{row.purpose}")
            self.assertEqual(len(row.code_hash), 64)

    def test_uses_a_constant_time_comparison(self):
        self.send()
        with mock.patch("apps.accounts.otp.hmac.compare_digest", wraps=__import__("hmac").compare_digest) as spy:
            self.verify(self.wrong_code())
        self.assertTrue(spy.called)

    def test_verify_is_rate_limited_per_ip(self):
        for _ in range(30):
            self.verify("123456", "login", OTHER)
        self.assertEqual(self.verify("123456", "login", OTHER).status_code, 429)
