from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import AuthSession
from .serializers import LoginSerializer, RefreshSerializer, RegisterSerializer, UserSerializer
from .services import issue_tokens, revoke_session

User = get_user_model()

INVALID_LOGIN = {"detail": "Invalid email or password."}  # same message for every failure (no account probing)


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        tokens = issue_tokens(user, request)
        return Response({"user": UserSerializer(user).data, **tokens}, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = User.objects.filter(email__iexact=data["email"].strip(), deleted_at__isnull=True).first()
        if user is None or not user.check_password(data["password"]) or not user.is_active:
            return Response(INVALID_LOGIN, status=status.HTTP_401_UNAUTHORIZED)

        user.last_login = timezone.now()
        user.save(update_fields=["last_login", "updated_at"])
        tokens = issue_tokens(user, request, data["platform"], data["device_name"])
        return Response({"user": UserSerializer(user).data, **tokens})


class RefreshView(APIView):
    """Swap a valid refresh token for a new access + refresh pair (old refresh token stops working)."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "refresh"

    def post(self, request):
        serializer = RefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            old = RefreshToken(serializer.validated_data["refresh"])
        except TokenError:
            return Response({"detail": "Token is invalid or expired."}, status=status.HTTP_401_UNAUTHORIZED)

        session = AuthSession.objects.select_related("user").filter(jti=str(old["jti"]), revoked_at__isnull=True).first()
        user = session.user if session else None
        if user is None or not user.is_active or user.deleted_at is not None:
            return Response({"detail": "Token is invalid or expired."}, status=status.HTTP_401_UNAUTHORIZED)

        revoke_session(session.jti)
        tokens = issue_tokens(user, request, session.platform or "web", session.device_name or "")
        return Response(tokens)


class LogoutView(APIView):
    """Revokes the session behind the given refresh token. Safe to call twice."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = RefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            revoke_session(str(token["jti"]))
        except TokenError:
            pass  # already expired/invalid: the user is effectively logged out
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)
