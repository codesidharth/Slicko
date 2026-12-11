from common.api_testing import ApiTestCase

from .models import AuthSession, User

OLD = "Tr1cky-Horse-Battery"
NEW = "Gl0wing-Purple-Otter"
URL = "/api/v1/auth/password/change/"


class ChangePasswordTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(email="asha@example.com", password=OLD, first_name="Asha")
        self.device_a = self.login()  # the device changing the password
        self.device_b = self.login()  # another device
        self.auth = {"HTTP_AUTHORIZATION": f"Bearer {self.device_a['access']}"}

    def login(self):
        return self.client.post("/api/v1/auth/login/", {"email": "asha@example.com", "password": OLD}, format="json").data

    def change(self, old=OLD, new=NEW, refresh=None, auth=True):
        body = {"old_password": old, "new_password": new, "refresh": refresh or self.device_a["refresh"]}
        return self.client.post(URL, body, format="json", **(self.auth if auth else {}))

    def refresh(self, token):
        return self.client.post("/api/v1/auth/token/refresh/", {"refresh": token}, format="json").status_code

    def test_requires_authentication(self):
        self.assertEqual(self.change(auth=False).status_code, 401)

    def test_success_changes_the_password(self):
        r = self.change()
        self.assertEqual(r.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW))
        self.assertFalse(self.user.check_password(OLD))
        login_new = self.client.post("/api/v1/auth/login/", {"email": "asha@example.com", "password": NEW}, format="json")
        self.assertEqual(login_new.status_code, 200)
        login_old = self.client.post("/api/v1/auth/login/", {"email": "asha@example.com", "password": OLD}, format="json")
        self.assertEqual(login_old.status_code, 401)

    def test_other_sessions_stop_working_but_the_current_one_still_works(self):
        self.change()
        self.assertEqual(self.refresh(self.device_b["refresh"]), 401)
        self.assertEqual(self.refresh(self.device_a["refresh"]), 200)

    def test_only_the_current_session_survives(self):
        self.change()
        live = AuthSession.objects.filter(user=self.user, revoked_at__isnull=True)
        self.assertEqual(live.count(), 1)

    def test_other_users_sessions_are_not_touched(self):
        other = User.objects.create_user(email="other@example.com", password=OLD)
        other_login = self.client.post("/api/v1/auth/login/", {"email": "other@example.com", "password": OLD}, format="json").data
        self.change()
        self.assertEqual(self.refresh(other_login["refresh"]), 200)
        self.assertEqual(AuthSession.objects.filter(user=other, revoked_at__isnull=True).count(), 1)

    def test_wrong_old_password(self):
        r = self.change(old="wrong-wrong-wrong")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["old_password"], ["Incorrect password."])
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(OLD))
        self.assertEqual(self.refresh(self.device_b["refresh"]), 200)  # nothing was revoked

    def test_new_password_must_pass_the_validators(self):
        for weak in ("short1", "password", "12345678", "asha@example.com"):
            r = self.change(new=weak)
            self.assertEqual(r.status_code, 400, weak)
            self.assertIn("new_password", r.data, weak)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(OLD))

    def test_new_password_similar_to_the_users_email_is_rejected(self):
        r = self.change(new="asha@example")
        self.assertEqual(r.status_code, 400)
        self.assertIn("new_password", r.data)

    def test_new_password_must_differ_from_the_old_one(self):
        r = self.change(new=OLD)
        self.assertEqual(r.status_code, 400)
        self.assertIn("new_password", r.data)

    def test_missing_fields(self):
        r = self.client.post(URL, {}, format="json", **self.auth)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.data), {"old_password", "new_password", "refresh"})

    def test_refresh_token_must_be_valid_and_belong_to_the_caller(self):
        for bad in ("junk", self.device_a["access"]):
            r = self.change(refresh=bad)
            self.assertEqual(r.status_code, 400, bad)
            self.assertIn("refresh", r.data)
        other = User.objects.create_user(email="other@example.com", password=OLD)
        other_login = self.client.post("/api/v1/auth/login/", {"email": "other@example.com", "password": OLD}, format="json").data
        r = self.change(refresh=other_login["refresh"])  # someone else's session
        self.assertEqual(r.status_code, 400)
        self.assertIn("refresh", r.data)
        self.assertEqual(AuthSession.objects.filter(user=other, revoked_at__isnull=True).count(), 1)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(OLD))

    def test_revoked_refresh_token_is_rejected(self):
        self.client.post("/api/v1/auth/logout/", {"refresh": self.device_b["refresh"]}, format="json")
        r = self.change(refresh=self.device_b["refresh"])
        self.assertEqual(r.status_code, 400)
        self.assertIn("refresh", r.data)

    def test_phone_only_account_gets_a_clear_error(self):
        phone_user = User.objects.create_user(phone="+919812345678")
        r = self.client.post(URL, {"old_password": "x", "new_password": NEW, "refresh": "x"}, format="json", **self.bearer(phone_user))
        self.assertEqual(r.status_code, 400)
        self.assertIn("old_password", r.data)

    def test_is_rate_limited(self):
        for _ in range(10):
            self.assertEqual(self.change(old="wrong-wrong-wrong").status_code, 400)
        self.assertEqual(self.change().status_code, 429)
