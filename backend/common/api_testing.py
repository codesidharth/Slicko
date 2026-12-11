"""Small helpers for API tests (kept out of test*.py so test discovery does not import it twice)."""
from django.core.cache import cache
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken


class ApiTestCase(APITestCase):
    """APITestCase that clears the cache first, so throttle counters never leak between tests."""

    def setUp(self):
        super().setUp()
        cache.clear()

    @staticmethod
    def bearer(user):
        """Authorization header kwargs for the test client: self.client.get(url, **self.bearer(user))."""
        return {"HTTP_AUTHORIZATION": f"Bearer {RefreshToken.for_user(user).access_token}"}
