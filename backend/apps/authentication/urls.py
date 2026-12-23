from django.urls import path

from .otp_views import (
    OtpLoginView,
    OtpRequestView,
    PasswordResetView,
    SignupResendView,
    SignupVerifyView,
    SignupView,
)
from .views import LoginView, LogoutView, MeView, RefreshView

urlpatterns = [
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("otp/request/", OtpRequestView.as_view(), name="auth-otp-request"),
    path("otp/login/", OtpLoginView.as_view(), name="auth-otp-login"),
    path("password/reset/", PasswordResetView.as_view(), name="auth-password-reset"),
    path("signup/", SignupView.as_view(), name="auth-signup"),
    path("signup/verify/", SignupVerifyView.as_view(), name="auth-signup-verify"),
    path("signup/resend/", SignupResendView.as_view(), name="auth-signup-resend"),
]
