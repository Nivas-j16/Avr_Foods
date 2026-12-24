from django.urls import path

from .otp_views import (
    OtpLoginView,
    OtpRequestView,
    PasswordResetView,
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
]
