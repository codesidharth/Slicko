import re
from datetime import timedelta
from io import StringIO
from unittest import mock

from django.core import mail
from django.test import override_settings
from django.utils import timezone

from common.api_testing import ApiTestCase

from .models import AuthSession, PasswordResetToken, User
from .password_reset import hash_token

OLD = "Tr1cky-Horse-Battery"
NEW = "Gl0wing-Purple-Otter"
FORGOT = "/api/v1/auth/password/forgot/"
RESET = "/api/v1/auth/password/reset/"


@override_settings(FRONTEND_URL="https://shop.example.com/", DEFAULT_FROM_EMAIL="SLICKO <no-reply@slicko.test>")
class PasswordResetTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(email="asha@example.com", password=OLD, first_name="Asha")

    def forgot(self, email="asha@example.com"):
        return self.client.post(FORGOT, {"email": email}, format="json")

    def reset(self, token, password=NEW):
        return self.client.post(RESET, {"token": token, "new_password": password}, format="json")

    def token_from_mail(self, index=-1):
        match = re.search(r"https://shop\.example\.com/reset-password\?token=([\w-]+)", mail.outbox[index].body)
        self.assertIsNotNone(match, mail.outbox[index].body)
        return match.group(1)

    # --- forgot ---
    def test_known_and_unknown_email_get_the_same_response(self):
        known = self.forgot()
        unknown = self.forgot("ghost@example.com")
        self.assertEqual(known.status_code, 200)
        self.assertEqual((known.status_code, known.data), (unknown.status_code, unknown.data))
        self.assertEqual(len(mail.outbox), 1)  # only the real account got an email
        self.assertEqual(PasswordResetToken.objects.count(), 1)

    def test_email_content_and_link(self):
        self.forgot("ASHA@Example.com")  # case-insensitive
        message = mail.outbox[0]
        self.assertEqual(message.to, ["asha@example.com"])
        self.assertEqual(message.from_email, "SLICKO <no-reply@slicko.test>")
        self.assertIn("reset-password?token=", message.body)
        self.assertTrue(len(self.token_from_mail()) >= 40)

    def test_raw_token_is_never_stored_only_its_sha256(self):
        self.forgot()
        raw = self.token_from_mail()
        row = PasswordResetToken.objects.get()
        self.assertNotEqual(row.token_hash, raw)
        self.assertEqual(row.token_hash, hash_token(raw))
        self.assertEqual(len(row.token_hash), 64)
        for value in (row.token_hash, str(row.user_id)):
            self.assertNotIn(raw, value)
        self.assertEqual(PasswordResetToken.objects.filter(token_hash=raw).count(), 0)

    def test_development_console_backend_prints_a_copy_pasteable_link(self):
        # Django's stock console backend quoted-printable encodes long lines ("=3D"), which breaks the link.
        out = StringIO()
        with override_settings(EMAIL_BACKEND="apps.accounts.mail.ReadableConsoleEmailBackend"), mock.patch("sys.stdout", out):
            self.forgot()
        printed = out.getvalue()
        token = re.search(r"https://shop\.example\.com/reset-password\?token=([\w-]+)\n", printed).group(1)
        self.assertNotIn("=3D", printed)
        self.assertEqual(len(token), 43)  # token_urlsafe(32), intact on one line
        self.assertIn("To:      asha@example.com", printed)
        self.assertIn("Subject: Reset your SLICKO password", printed)
        self.assertEqual(PasswordResetToken.objects.get().token_hash, hash_token(token))

    def test_token_is_valid_for_one_hour(self):
        self.forgot()
        row = PasswordResetToken.objects.get()
        self.assertAlmostEqual((row.expires_at - row.created_at).total_seconds(), 3600, delta=5)

    def test_inactive_or_deleted_accounts_get_no_email_but_the_same_response(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        r = self.forgot()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)
        User.objects.filter(pk=self.user.pk).update(is_active=True, deleted_at=timezone.now())
        self.assertEqual(self.forgot().status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_a_new_request_invalidates_the_older_link(self):
        self.forgot()
        first = self.token_from_mail()
        self.forgot()
        second = self.token_from_mail()
        self.assertNotEqual(first, second)
        self.assertEqual(self.reset(first).status_code, 400)
        self.assertEqual(self.reset(second).status_code, 200)

    def test_email_failure_is_not_revealed(self):
        with override_settings(EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend", EMAIL_HOST="127.0.0.1", EMAIL_PORT=1), \
                self.assertLogs("apps.accounts.password_reset", "ERROR"):
            r = self.forgot()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data, self.forgot("ghost@example.com").data)

    def test_invalid_email_format_is_a_400(self):
        r = self.client.post(FORGOT, {"email": "nope"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("email", r.data)

    def test_forgot_is_rate_limited(self):
        for _ in range(5):
            self.assertEqual(self.forgot().status_code, 200)
        self.assertEqual(self.forgot().status_code, 429)

    # --- reset ---
    def test_reset_sets_the_password(self):
        self.forgot()
        r = self.reset(self.token_from_mail())
        self.assertEqual(r.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW))
        ok = self.client.post("/api/v1/auth/login/", {"email": "asha@example.com", "password": NEW}, format="json")
        self.assertEqual(ok.status_code, 200)
        old = self.client.post("/api/v1/auth/login/", {"email": "asha@example.com", "password": OLD}, format="json")
        self.assertEqual(old.status_code, 401)

    def test_token_is_single_use(self):
        self.forgot()
        raw = self.token_from_mail()
        self.assertEqual(self.reset(raw).status_code, 200)
        again = self.reset(raw, "An0ther-Strong-Pass")
        self.assertEqual(again.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW))
        self.assertIsNotNone(PasswordResetToken.objects.get().used_at)

    def test_expired_token_is_rejected(self):
        self.forgot()
        raw = self.token_from_mail()
        PasswordResetToken.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.reset(raw).status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(OLD))

    def test_unknown_used_and_expired_tokens_give_one_identical_error(self):
        self.forgot()
        raw = self.token_from_mail()
        unknown = self.reset("not-a-real-token")
        self.reset(raw)
        used = self.reset(raw)
        self.forgot()
        raw2 = self.token_from_mail()
        PasswordResetToken.objects.filter(token_hash=hash_token(raw2)).update(expires_at=timezone.now() - timedelta(minutes=1))
        expired = self.reset(raw2)
        for r in (unknown, used, expired):
            self.assertEqual(r.status_code, 400)
            self.assertEqual(r.data, unknown.data)
        self.assertEqual(list(unknown.data), ["detail"])

    def test_all_sessions_are_revoked(self):
        sessions = [self.client.post("/api/v1/auth/login/", {"email": "asha@example.com", "password": OLD}, format="json").data
                    for _ in range(3)]
        self.forgot()
        self.assertEqual(self.reset(self.token_from_mail()).status_code, 200)
        self.assertEqual(AuthSession.objects.filter(user=self.user, revoked_at__isnull=True).count(), 0)
        for s in sessions:
            r = self.client.post("/api/v1/auth/token/refresh/", {"refresh": s["refresh"]}, format="json")
            self.assertEqual(r.status_code, 401)

    def test_weak_password_is_rejected_and_the_token_stays_usable(self):
        self.forgot()
        raw = self.token_from_mail()
        for weak in ("short1", "password", "12345678", "asha@example.com"):
            r = self.reset(raw, weak)
            self.assertEqual(r.status_code, 400, weak)
            self.assertIn("new_password", r.data, weak)
        self.assertIsNone(PasswordResetToken.objects.get().used_at)
        self.assertEqual(self.reset(raw).status_code, 200)

    def test_reset_for_a_user_deactivated_after_the_request_fails(self):
        self.forgot()
        raw = self.token_from_mail()
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        self.assertEqual(self.reset(raw).status_code, 400)

    def test_missing_fields(self):
        r = self.client.post(RESET, {}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.data), {"token", "new_password"})

    def test_reset_is_rate_limited(self):
        for _ in range(10):
            self.assertEqual(self.reset("bad-token").status_code, 400)
        self.assertEqual(self.reset("bad-token").status_code, 429)

    def test_a_token_works_for_its_own_user_only(self):
        other = User.objects.create_user(email="other@example.com", password=OLD)
        self.forgot()
        self.reset(self.token_from_mail())
        other.refresh_from_db()
        self.assertTrue(other.check_password(OLD))
