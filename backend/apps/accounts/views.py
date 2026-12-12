
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.shortcuts import get_object_or_404

from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from drf_spectacular.utils import extend_schema, inline_serializer, OpenApiTypes
from .models import AuthSession
from common.permissions import IsActiveUser

from . import otp, password_reset
from .addresses import live_addresses, set_default, soft_delete_address
from .serializers import (
    AddressSerializer,
    ChangePasswordSerializer,
    DeactivateSerializer,
    ForgotPasswordSerializer,
    LoginSerializer,
    OtpSendSerializer,
    OtpVerifySerializer,
    ProfileUpdateSerializer,
    RefreshSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    UserSerializer,
    validate_new_password,
)
from .services import (
    has_password,
    issue_tokens,
    revoke_all_sessions,
    revoke_session,
)


User = get_user_model()

INVALID_LOGIN = {
    "detail": "Invalid email or password."
}


# ---------------------------------------------------------------------------
# Swagger response schemas
# ---------------------------------------------------------------------------

TokenPairResponse = inline_serializer(
    name="TokenPairResponse",
    fields={
        "access": serializers.CharField(),
        "refresh": serializers.CharField(),
    },
)

AuthenticationResponse = inline_serializer(
    name="AuthenticationResponse",
    fields={
        "user": UserSerializer(),
        "access": serializers.CharField(),
        "refresh": serializers.CharField(),
    },
)

MessageResponse = inline_serializer(
    name="MessageResponse",
    fields={
        "detail": serializers.CharField(),
    },
)

OtpRateLimitResponse = inline_serializer(
    name="OtpRateLimitResponse",
    fields={
        "detail": serializers.CharField(),
        "retry_after": serializers.IntegerField(),
    },
)


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "register"

    @extend_schema(
        tags=["Authentication"],
        summary="Register a new account",
        description="Creates a customer account and returns the user profile and JWT tokens.",
        request=RegisterSerializer,
        responses={
            201: AuthenticationResponse,
            400: OpenApiTypes.OBJECT,
        },
        operation_id="auth_register",
    )
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.save()
        tokens = issue_tokens(user, request)

        return Response(
            {
                "user": UserSerializer(
                    user,
                    context={"request": request}
                ).data,
                **tokens,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "login"

    @extend_schema(
        tags=["Authentication"],
        summary="Login with email and password",
        description="Authenticates the user and returns the user profile and JWT tokens.",
        request=LoginSerializer,
        responses={
            200: AuthenticationResponse,
            401: OpenApiTypes.OBJECT,
        },
        operation_id="auth_login",
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = User.objects.filter(
            email__iexact=data["email"].strip(),
            deleted_at__isnull=True,
        ).first()

        if (
            user is None
            or not user.check_password(data["password"])
            or not user.is_active
        ):
            return Response(
                INVALID_LOGIN,
                status=status.HTTP_401_UNAUTHORIZED,
            )

        user.last_login = timezone.now()
        user.save(update_fields=["last_login", "updated_at"])

        tokens = issue_tokens(
            user,
            request,
            data["platform"],
            data["device_name"],
        )

        return Response(
            {
                "user": UserSerializer(
                    user,
                    context={"request": request}
                ).data,
                **tokens,
            }
        )


class RefreshView(APIView):
    """Swap a valid refresh token for a new access + refresh pair."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "refresh"

    @extend_schema(
        tags=["Authentication"],
        summary="Refresh JWT tokens",
        description="Exchanges a valid refresh token for a new access and refresh token pair. The old refresh token is revoked.",
        request=RefreshSerializer,
        responses={
            200: TokenPairResponse,
            401: OpenApiTypes.OBJECT,
        },
        operation_id="auth_refresh",
    )
    def post(self, request):
        serializer = RefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            old = RefreshToken(serializer.validated_data["refresh"])
        except TokenError:
            return Response(
                {"detail": "Token is invalid or expired."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        session = AuthSession.objects.select_related("user").filter(
            jti=str(old["jti"]),
            revoked_at__isnull=True,
        ).first()

        user = session.user if session else None

        if (
            user is None
            or not user.is_active
            or user.deleted_at is not None
        ):
            return Response(
                {"detail": "Token is invalid or expired."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        revoke_session(session.jti)

        tokens = issue_tokens(
            user,
            request,
            session.platform or "web",
            session.device_name or "",
        )

        return Response(tokens)


class LogoutView(APIView):
    """Revokes the session behind the given refresh token."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        tags=["Authentication"],
        summary="Logout",
        description="Revokes the session associated with the supplied refresh token. Safe to call more than once.",
        request=RefreshSerializer,
        responses={
            204: None,
        },
        operation_id="auth_logout",
    )
    def post(self, request):
        serializer = RefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            revoke_session(str(token["jti"]))
        except TokenError:
            pass

        return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# User account and profile
# ---------------------------------------------------------------------------

class MeView(APIView):
    """GET the signed-in user; PATCH to edit the profile."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Account"],
        summary="Get current user profile",
        responses={
            200: UserSerializer,
        },
        operation_id="account_me_retrieve",
    )
    def get(self, request):
        return Response(
            UserSerializer(
                request.user,
                context={"request": request},
            ).data
        )

    @extend_schema(
        tags=["Account"],
        summary="Update current user profile",
        description="Updates profile fields. Supports JSON and multipart form data for avatar uploads.",
        request=ProfileUpdateSerializer,
        responses={
            200: UserSerializer,
        },
        operation_id="account_me_update",
    )
    def patch(self, request):
        serializer = ProfileUpdateSerializer(
            request.user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)

        user = serializer.save()

        return Response(
            UserSerializer(
                user,
                context={"request": request},
            ).data
        )


class DeactivateView(APIView):
    """Soft-deletes the account and signs it out everywhere."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "deactivate"

    @extend_schema(
        tags=["Account"],
        summary="Deactivate account",
        description="Soft-deletes the current account and revokes all active sessions. Password-less accounts do not need a password.",
        request=DeactivateSerializer,
        responses={
            204: None,
        },
        operation_id="account_deactivate",
    )
    def post(self, request):
        serializer = DeactivateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = request.user

        if has_password(user):
            password = serializer.validated_data.get("password")

            if not password:
                raise serializers.ValidationError({
                    "password": ["Enter your password to confirm."]
                })

            if not user.check_password(password):
                raise serializers.ValidationError({
                    "password": ["Incorrect password."]
                })

        with transaction.atomic():
            user.is_active = False
            user.deleted_at = timezone.now()

            user.save(
                update_fields=[
                    "is_active",
                    "deleted_at",
                    "updated_at",
                ]
            )

            revoke_all_sessions(user)

        return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Address book
# ---------------------------------------------------------------------------

class AddressListCreateView(generics.ListCreateAPIView):
    serializer_class = AddressSerializer
    permission_classes = [IsActiveUser]

    @extend_schema(
        tags=["Addresses"],
        summary="List saved addresses",
        responses={
            200: AddressSerializer(many=True),
        },
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        tags=["Addresses"],
        summary="Add a new address",
        request=AddressSerializer,
        responses={
            201: AddressSerializer,
        },
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)

    def get_queryset(self):
        return live_addresses(
            self.request.user
        ).order_by(
            "-is_default_shipping",
            "-is_default_billing",
            "-created_at",
            "-id",
        )


class AddressDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = AddressSerializer
    permission_classes = [IsActiveUser]
    lookup_field = "public_id"
    http_method_names = ["get", "patch", "delete", "head", "options"]

    @extend_schema(
        tags=["Addresses"],
        summary="Get address details",
        responses={
            200: AddressSerializer,
        },
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        tags=["Addresses"],
        summary="Update saved address",
        request=AddressSerializer,
        responses={
            200: AddressSerializer,
        },
    )
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)

    @extend_schema(
        tags=["Addresses"],
        summary="Delete saved address",
        description="Soft-deletes the selected address.",
        responses={
            204: None,
        },
    )
    def delete(self, request, *args, **kwargs):
        return super().delete(request, *args, **kwargs)

    def get_queryset(self):
        return live_addresses(self.request.user)

    def perform_destroy(self, instance):
        soft_delete_address(instance)


class SetDefaultAddressView(APIView):
    permission_classes = [IsActiveUser]
    kind = None

    @extend_schema(
        tags=["Addresses"],
        summary="Set default address",
        description="Sets the selected address as the default shipping or billing address, depending on the endpoint.",
        responses={
            200: AddressSerializer,
        },
    )
    def post(self, request, public_id):
        address = get_object_or_404(
            live_addresses(request.user),
            public_id=public_id,
        )

        address = set_default(address, self.kind)

        return Response(
            AddressSerializer(
                address,
                context={"request": request},
            ).data
        )


# ---------------------------------------------------------------------------
# Password management
# ---------------------------------------------------------------------------

class ChangePasswordView(APIView):
    """Changes the password while keeping the current session signed in."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "password_change"

    @extend_schema(
        tags=["Account"],
        summary="Change password",
        description="Requires the current password and the current session's refresh token. Other sessions are revoked.",
        request=ChangePasswordSerializer,
        responses={
            200: MessageResponse,
        },
        operation_id="password_change",
    )
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        user = request.user

        if not has_password(user):
            raise serializers.ValidationError({
                "old_password": [
                    'This account has no password yet. Use "Forgot password" to set one.'
                ]
            })

        if not user.check_password(data["old_password"]):
            raise serializers.ValidationError({
                "old_password": ["Incorrect password."]
            })

        try:
            jti = str(RefreshToken(data["refresh"])["jti"])
        except TokenError:
            jti = None

        if (
            jti is None
            or not AuthSession.objects.filter(
                user=user,
                jti=jti,
                revoked_at__isnull=True,
            ).exists()
        ):
            raise serializers.ValidationError({
                "refresh": [
                    "This session is not valid. Please sign in again."
                ]
            })

        if data["old_password"] == data["new_password"]:
            raise serializers.ValidationError({
                "new_password": [
                    "The new password must be different from the current one."
                ]
            })

        try:
            validate_new_password(data["new_password"], user)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({
                "new_password": exc.detail
            })

        user.set_password(data["new_password"])
        user.save(update_fields=["password", "updated_at"])

        revoke_all_sessions(user, except_jti=jti)

        return Response({
            "detail": "Password changed. Your other devices have been signed out."
        })


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "password_forgot"

    @extend_schema(
        tags=["Account"],
        summary="Request password reset",
        description="Requests a password reset email. The response is designed not to reveal whether the email address exists.",
        request=ForgotPasswordSerializer,
        responses={
            200: OpenApiTypes.OBJECT,
        },
        operation_id="password_forgot",
    )
    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        password_reset.request_reset(
            serializer.validated_data["email"]
        )

        return Response(password_reset.FORGOT_OK)


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "password_reset"

    @extend_schema(
        tags=["Account"],
        summary="Reset password",
        description="Resets the password using a valid password-reset token.",
        request=ResetPasswordSerializer,
        responses={
            200: MessageResponse,
            400: OpenApiTypes.OBJECT,
        },
        operation_id="password_reset",
    )
    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        with transaction.atomic():
            token = password_reset.find_valid_token(data["token"])

            if token is None:
                return Response(
                    password_reset.INVALID_TOKEN,
                    status=status.HTTP_400_BAD_REQUEST,
                )

            try:
                validate_new_password(data["new_password"], token.user)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({
                    "new_password": exc.detail
                })

            password_reset.finish_reset(
                token,
                data["new_password"],
            )

        return Response({
            "detail": "Password updated. You can now sign in."
        })


# ---------------------------------------------------------------------------
# Phone OTP
# ---------------------------------------------------------------------------

class OtpSendView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "otp_send"

    @extend_schema(
        tags=["Authentication"],
        summary="Send OTP",
        description="Requests a one-time password for signup or login. Rate-limited requests return HTTP 429.",
        request=OtpSendSerializer,
        responses={
            200: OpenApiTypes.OBJECT,
            429: OtpRateLimitResponse,
        },
        operation_id="otp_send",
    )
    def post(self, request):
        serializer = OtpSendSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            return Response(
                otp.send_code(
                    serializer.validated_data["phone"],
                    serializer.validated_data["purpose"],
                )
            )

        except otp.OtpRateLimited as exc:
            body = {
                "detail": f"Please wait {exc.wait} seconds before requesting another code.",
                "retry_after": exc.wait,
            }

            return Response(
                body,
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={"Retry-After": str(exc.wait)},
            )


class OtpVerifyView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "otp_verify"

    @extend_schema(
        tags=["Authentication"],
        summary="Verify OTP",
        description="Verifies the OTP and returns the user profile and JWT tokens. Signup verification returns HTTP 201; login verification returns HTTP 200.",
        request=OtpVerifySerializer,
        responses={
            200: AuthenticationResponse,
            201: AuthenticationResponse,
        },
        operation_id="otp_verify",
    )
    def post(self, request):
        serializer = OtpVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        user = otp.verify_code(
            data["phone"],
            data["purpose"],
            data["code"],
        )

        tokens = issue_tokens(
            user,
            request,
            data["platform"],
            data["device_name"],
        )

        body = {
            "user": UserSerializer(
                user,
                context={"request": request},
            ).data,
            **tokens,
        }

        return Response(
            body,
            status=(
                status.HTTP_201_CREATED
                if data["purpose"] == "signup"
                else status.HTTP_200_OK
            ),
        )
