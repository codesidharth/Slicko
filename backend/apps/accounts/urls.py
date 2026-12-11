from django.urls import path

from .views import (
    AddressDetailView, AddressListCreateView, ChangePasswordView, DeactivateView, ForgotPasswordView, LoginView,
    LogoutView, MeView, OtpSendView, OtpVerifyView, RefreshView, RegisterView, ResetPasswordView,
    SetDefaultAddressView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("token/refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("me/deactivate/", DeactivateView.as_view(), name="auth-deactivate"),

    path("addresses/", AddressListCreateView.as_view(), name="address-list"),
    path("addresses/<uuid:public_id>/", AddressDetailView.as_view(), name="address-detail"),
    path("addresses/<uuid:public_id>/set-default-shipping/", SetDefaultAddressView.as_view(kind="shipping"), name="address-default-shipping"),
    path("addresses/<uuid:public_id>/set-default-billing/", SetDefaultAddressView.as_view(kind="billing"), name="address-default-billing"),

    path("password/change/", ChangePasswordView.as_view(), name="password-change"),
    path("password/forgot/", ForgotPasswordView.as_view(), name="password-forgot"),
    path("password/reset/", ResetPasswordView.as_view(), name="password-reset"),

    path("otp/send/", OtpSendView.as_view(), name="otp-send"),
    path("otp/verify/", OtpVerifyView.as_view(), name="otp-verify"),
]
