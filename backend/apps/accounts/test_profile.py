import io
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from PIL import Image

from common.api_testing import ApiTestCase

from .avatars import MAX_AVATAR_BYTES
from .models import AuthSession, User
from .serializers import years_ago

PASSWORD = "Tr1cky-Horse-Battery"


def image_bytes(fmt="PNG", size=(40, 40)):
    buffer = io.BytesIO()
    Image.new("RGB", size, (200, 80, 40)).save(buffer, format=fmt)
    return buffer.getvalue()


def upload(name="me.png", fmt="PNG", content_type="image/png", data=None):
    return SimpleUploadedFile(name, data if data is not None else image_bytes(fmt), content_type=content_type)


class ProfileTestCase(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.media_root = tempfile.mkdtemp()
        override = override_settings(MEDIA_ROOT=self.media_root, MEDIA_URL="/media/")
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(shutil.rmtree, self.media_root, ignore_errors=True)

        self.user = User.objects.create_user(email="asha@example.com", phone="+919876543210", password=PASSWORD,
                                             first_name="Asha", last_name="Rao")
        self.auth = self.bearer(self.user)
        self.url = "/api/v1/auth/me/"

    def patch(self, data, **kw):
        return self.client.patch(self.url, data, format=kw.pop("format", "json"), **self.auth, **kw)

    def avatar_dir(self):
        return Path(self.media_root) / "avatars" / str(self.user.public_id)

    def avatar_files(self):
        return sorted(self.avatar_dir().glob("*")) if self.avatar_dir().exists() else []


class ProfileEditTests(ProfileTestCase):
    def test_get_still_works(self):
        r = self.client.get(self.url, **self.auth)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["email"], "asha@example.com")
        self.assertIsNone(r.data["avatar_url"])

    def test_has_password_flag(self):
        self.assertIs(self.client.get(self.url, **self.auth).data["has_password"], True)
        phone_user = User.objects.create_user(phone="+919812345678")
        self.assertIs(self.client.get(self.url, **self.bearer(phone_user)).data["has_password"], False)
        self.assertEqual(self.patch({"has_password": False}).status_code, 400)  # read-only like the rest

    def test_patch_requires_authentication(self):
        self.assertEqual(self.client.patch(self.url, {"first_name": "X"}, format="json").status_code, 401)

    def test_put_is_not_allowed(self):
        self.assertEqual(self.client.put(self.url, {"first_name": "X"}, format="json", **self.auth).status_code, 405)

    def test_patch_updates_editable_fields_and_returns_the_user(self):
        r = self.patch({"first_name": "Anaya", "last_name": "Iyer", "date_of_birth": "1995-04-12", "gender": "female"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.data["first_name"], r.data["last_name"]), ("Anaya", "Iyer"))
        self.assertEqual(r.data["date_of_birth"], "1995-04-12")
        self.assertEqual(r.data["gender"], "female")
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Anaya")
        self.assertEqual(str(self.user.date_of_birth), "1995-04-12")

    def test_patch_is_partial_and_empty_body_changes_nothing(self):
        self.assertEqual(self.patch({"first_name": "Anaya"}).data["last_name"], "Rao")
        r = self.patch({})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["first_name"], "Anaya")

    def test_names_are_trimmed_and_length_limited(self):
        self.assertEqual(self.patch({"first_name": "  Anaya  "}).data["first_name"], "Anaya")
        r = self.patch({"first_name": "x" * 101})
        self.assertEqual(r.status_code, 400)
        self.assertIn("first_name", r.data)
        self.assertEqual(self.patch({"last_name": "y" * 101}).status_code, 400)

    def test_names_may_be_cleared(self):
        r = self.patch({"first_name": "", "last_name": ""})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["first_name"], "")

    # --- read-only fields: rejected with a clear 400 ---
    def test_read_only_fields_are_rejected_and_nothing_changes(self):
        attempts = {
            "email": "hacker@example.com", "phone": "+911111111111", "role": "admin",
            "email_verified_at": "2026-01-01T00:00:00Z", "phone_verified_at": "2026-01-01T00:00:00Z",
            "id": "00000000-0000-0000-0000-000000000000", "created_at": "2020-01-01T00:00:00Z",
            "avatar_url": "https://evil.example/x.png",
        }
        for field, value in attempts.items():
            r = self.patch({field: value, "first_name": "Changed"})
            self.assertEqual(r.status_code, 400, field)
            self.assertEqual(r.data[field], ["This field is read-only."], field)
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, "customer")
        self.assertEqual(self.user.email, "asha@example.com")
        self.assertEqual(self.user.phone, "+919876543210")
        self.assertEqual(self.user.first_name, "Asha")  # the whole request was refused

    def test_all_read_only_fields_are_reported_together(self):
        r = self.patch({"email": "a@b.co", "role": "admin"})
        self.assertEqual(set(r.data), {"email", "role"})

    # --- date of birth ---
    def test_date_of_birth_rules(self):
        today = timezone.localdate()
        oldest = years_ago(today, 120)
        cases = [
            (today, 200), (today - timedelta(days=1), 200), (oldest, 200),
            (today + timedelta(days=1), 400), (oldest - timedelta(days=1), 400),
        ]
        for dob, expected in cases:
            r = self.patch({"date_of_birth": dob.isoformat()})
            self.assertEqual(r.status_code, expected, dob)
            if expected == 400:
                self.assertIn("date_of_birth", r.data)

    def test_date_of_birth_bad_format_and_clearing(self):
        self.assertEqual(self.patch({"date_of_birth": "12/04/1995"}).status_code, 400)
        self.assertEqual(self.patch({"date_of_birth": "not-a-date"}).status_code, 400)
        self.patch({"date_of_birth": "1995-04-12"})
        r = self.patch({"date_of_birth": None})
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.data["date_of_birth"])

    # --- gender ---
    def test_gender_choices(self):
        for value in ("male", "female", "other", "undisclosed"):
            self.assertEqual(self.patch({"gender": value}).data["gender"], value)
        r = self.patch({"gender": "robot"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("gender", r.data)
        self.assertIsNone(self.patch({"gender": None}).data["gender"])


class AvatarTests(ProfileTestCase):
    def upload_avatar(self, **kw):
        return self.patch({"avatar": upload(**kw)}, format="multipart")

    def test_upload_each_allowed_format(self):
        cases = [("a.png", "PNG", "image/png", ".png"), ("a.jpg", "JPEG", "image/jpeg", ".jpg"),
                 ("a.webp", "WEBP", "image/webp", ".webp")]
        for name, fmt, content_type, extension in cases:
            r = self.upload_avatar(name=name, fmt=fmt, content_type=content_type)
            self.assertEqual(r.status_code, 200, fmt)
            url = r.data["avatar_url"]
            self.assertTrue(url.startswith(f"http://testserver/media/avatars/{self.user.public_id}/"), url)
            self.assertTrue(url.endswith(extension), url)

    def test_file_is_saved_under_media_root_avatars_public_id(self):
        self.upload_avatar()
        files = self.avatar_files()
        self.assertEqual(len(files), 1)
        self.assertEqual(Image.open(files[0]).format, "PNG")

    def test_avatar_url_is_absolute_on_get_too(self):
        self.upload_avatar()
        r = self.client.get(self.url, **self.auth)
        self.assertTrue(r.data["avatar_url"].startswith("http://testserver/media/avatars/"))

    def test_the_clients_file_name_is_never_used(self):
        r = self.upload_avatar(name="../../evil.php.png")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("evil", r.data["avatar_url"])
        self.assertEqual(len(self.avatar_files()), 1)
        self.assertEqual(list(Path(self.media_root).rglob("evil*")), [])

    def test_extension_follows_the_real_format_not_the_claimed_one(self):
        r = self.upload_avatar(name="really-a-jpeg.png", fmt="JPEG", content_type="image/png")
        self.assertTrue(r.data["avatar_url"].endswith(".jpg"))

    def test_disallowed_but_valid_image_formats_are_rejected(self):
        for fmt, name, content_type in (("GIF", "a.gif", "image/gif"), ("BMP", "a.bmp", "image/bmp")):
            r = self.upload_avatar(name=name, fmt=fmt, content_type=content_type)
            self.assertEqual(r.status_code, 400, fmt)
            self.assertEqual(r.data["avatar"], ["Upload a JPEG, PNG or WebP image."])
        self.assertEqual(self.avatar_files(), [])

    def test_non_images_and_corrupt_images_are_rejected(self):
        for data in (b"<?php echo 1; ?>", b"just text", image_bytes()[:30]):
            r = self.upload_avatar(name="x.png", data=data)
            self.assertEqual(r.status_code, 400)
            self.assertIn("avatar", r.data)
        self.assertEqual(self.avatar_files(), [])

    def test_size_limit_is_two_megabytes(self):
        too_big = image_bytes() + b"\0" * (MAX_AVATAR_BYTES - len(image_bytes()) + 1)
        self.assertEqual(len(too_big), MAX_AVATAR_BYTES + 1)
        r = self.upload_avatar(data=too_big)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["avatar"], ["Image must be 2 MB or smaller."])
        exactly = image_bytes() + b"\0" * (MAX_AVATAR_BYTES - len(image_bytes()))
        self.assertEqual(len(exactly), MAX_AVATAR_BYTES)
        self.assertEqual(self.upload_avatar(data=exactly).status_code, 200)

    def test_avatar_must_be_a_file_not_text(self):
        r = self.patch({"avatar": "https://evil.example/x.png"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("avatar", r.data)

    def test_replacing_the_avatar_deletes_the_old_file(self):
        first = self.upload_avatar().data["avatar_url"]
        second = self.upload_avatar(name="b.jpg", fmt="JPEG", content_type="image/jpeg").data["avatar_url"]
        self.assertNotEqual(first, second)
        self.assertEqual(len(self.avatar_files()), 1)
        self.assertTrue(self.avatar_files()[0].name.endswith(".jpg"))

    def test_avatar_can_be_cleared_with_multipart_empty_value(self):
        self.upload_avatar()
        r = self.patch({"avatar": ""}, format="multipart")
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.data["avatar_url"])
        self.assertEqual(self.avatar_files(), [])
        self.user.refresh_from_db()
        self.assertIsNone(self.user.avatar_url)

    def test_avatar_can_be_cleared_with_json_null(self):
        self.upload_avatar()
        r = self.patch({"avatar": None})
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.data["avatar_url"])
        self.assertEqual(self.avatar_files(), [])

    def test_clearing_when_there_is_no_avatar_is_fine(self):
        self.assertEqual(self.patch({"avatar": None}).status_code, 200)

    def test_other_fields_can_change_in_the_same_multipart_request(self):
        r = self.patch({"first_name": "Anaya", "avatar": upload()}, format="multipart")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["first_name"], "Anaya")
        self.assertTrue(r.data["avatar_url"])

    def test_a_rejected_request_does_not_touch_the_existing_avatar(self):
        self.upload_avatar()
        r = self.patch({"first_name": "x" * 101, "avatar": upload()}, format="multipart")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(len(self.avatar_files()), 1)

    def test_external_avatar_urls_are_passed_through_unchanged(self):
        User.objects.filter(pk=self.user.pk).update(avatar_url="https://cdn.example.com/pic.jpg")
        r = self.client.get(self.url, **self.auth)
        self.assertEqual(r.data["avatar_url"], "https://cdn.example.com/pic.jpg")
        self.assertEqual(self.patch({"avatar": None}).status_code, 200)  # clearing must not try to delete it

    def test_login_and_register_responses_carry_an_absolute_avatar_url(self):
        self.upload_avatar()
        r = self.client.post("/api/v1/auth/login/", {"email": "asha@example.com", "password": PASSWORD}, format="json")
        self.assertTrue(r.data["user"]["avatar_url"].startswith("http://testserver/media/avatars/"))


class DeactivateTests(ProfileTestCase):
    def setUp(self):
        super().setUp()
        self.url = "/api/v1/auth/me/deactivate/"
        login = self.client.post("/api/v1/auth/login/", {"email": "asha@example.com", "password": PASSWORD}, format="json")
        self.refresh = login.data["refresh"]
        self.auth = {"HTTP_AUTHORIZATION": f"Bearer {login.data['access']}"}

    def deactivate(self, data=None):
        return self.client.post(self.url, data or {}, format="json", **self.auth)

    def test_requires_authentication(self):
        self.assertEqual(self.client.post(self.url, {"password": PASSWORD}, format="json").status_code, 401)

    def test_password_is_required_for_accounts_that_have_one(self):
        r = self.deactivate()
        self.assertEqual(r.status_code, 400)
        self.assertIn("password", r.data)
        self.assertEqual(self.deactivate({"password": ""}).status_code, 400)

    def test_wrong_password_is_rejected_and_account_stays_active(self):
        r = self.deactivate({"password": "wrong-wrong-wrong"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["password"], ["Incorrect password."])
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)
        self.assertIsNone(self.user.deleted_at)

    def test_correct_password_deactivates_soft_deletes_and_returns_204(self):
        r = self.deactivate({"password": PASSWORD})
        self.assertEqual(r.status_code, 204)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertIsNotNone(self.user.deleted_at)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())  # soft delete: row is kept

    def test_all_sessions_are_revoked_and_tokens_stop_working(self):
        self.client.post("/api/v1/auth/login/", {"email": "asha@example.com", "password": PASSWORD}, format="json")  # 2nd device
        self.assertEqual(AuthSession.objects.filter(user=self.user, revoked_at__isnull=True).count(), 2)
        self.deactivate({"password": PASSWORD})
        self.assertEqual(AuthSession.objects.filter(user=self.user, revoked_at__isnull=True).count(), 0)
        self.assertEqual(self.client.post("/api/v1/auth/token/refresh/", {"refresh": self.refresh}, format="json").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/auth/me/", **self.auth).status_code, 401)  # old access token too
        r = self.client.post("/api/v1/auth/login/", {"email": "asha@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 401)

    def test_phone_only_account_needs_no_password(self):
        phone_user = User.objects.create_user(phone="+919812345678")
        r = self.client.post(self.url, {}, format="json", **self.bearer(phone_user))
        self.assertEqual(r.status_code, 204)
        phone_user.refresh_from_db()
        self.assertFalse(phone_user.is_active)

    def test_password_guessing_is_rate_limited(self):
        for _ in range(5):
            self.assertEqual(self.deactivate({"password": "wrong-wrong-wrong"}).status_code, 400)
        self.assertEqual(self.deactivate({"password": PASSWORD}).status_code, 429)
