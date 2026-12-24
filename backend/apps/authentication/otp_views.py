from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit_logs.services import log_action
from apps.users.models import LoginHistory, User
from apps.users.serializers import RoleSerializer

from .models import EmailCode
from .otp import CodeError, issue_code, verify_code

GENERIC_REQUEST_MESSAGE = "If an account with this email exists, a verification code has been sent."
GENERIC_CODE_ERROR = "The code is invalid or has expired."


def _find_user(email):
    """Active user with this email, or None. Email matching ignores case."""
    if not email:
        return None
    return User.objects.filter(email__iexact=email.strip(), is_active=True).exclude(email="").first()


def _client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class OtpRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()
    purpose = serializers.ChoiceField(choices=[EmailCode.Purpose.LOGIN, EmailCode.Purpose.PASSWORD_RESET])


class OtpRequestView(APIView):
    """
    Email a verification code. The response is the same whether or not the email
    belongs to an account, so the endpoint cannot be used to find registered emails.
    """

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp"

    @extend_schema(request=OtpRequestSerializer, responses={200: dict})
    def post(self, request):
        serializer = OtpRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = _find_user(serializer.validated_data["email"])
        if user is not None:
            issue_code(user, serializer.validated_data["purpose"])
        return Response({"detail": GENERIC_REQUEST_MESSAGE})


class OtpLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.RegexField(r"^\d{6}$", error_messages={"invalid": "Enter the 6-digit code."})


class OtpLoginView(APIView):
    """Sign in with the emailed code instead of a password."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp"

    @extend_schema(request=OtpLoginSerializer, responses={200: dict})
    def post(self, request):
        serializer = OtpLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        ip = _client_ip(request)
        user_agent = request.META.get("HTTP_USER_AGENT", "")[:255]

        user = _find_user(email)
        try:
            if user is None:
                raise CodeError(GENERIC_CODE_ERROR)
            verify_code(user, EmailCode.Purpose.LOGIN, serializer.validated_data["code"])
        except CodeError as exc:
            LoginHistory.objects.create(
                user=user, username=email[:150], success=False, ip_address=ip, user_agent=user_agent
            )
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        LoginHistory.objects.create(
            user=user, username=user.username, success=True, ip_address=ip, user_agent=user_agent
        )
        refresh = RefreshToken.for_user(user)
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": {
                "id": user.id,
                "username": user.username,
                "full_name": user.get_full_name() or user.username,
                "role": RoleSerializer(user.role).data if user.role else None,
                "is_super_admin": user.is_super_admin,
            },
        })


class PasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.RegexField(r"^\d{6}$", error_messages={"invalid": "Enter the 6-digit code."})
    new_password = serializers.CharField(write_only=True, min_length=8, max_length=128)


class PasswordResetView(APIView):
    """Set a new password using the emailed reset code. Signs out all existing sessions."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp"

    @extend_schema(request=PasswordResetSerializer, responses={200: dict})
    def post(self, request):
        serializer = PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = _find_user(data["email"])
        try:
            if user is None:
                raise CodeError(GENERIC_CODE_ERROR)
            verify_code(user, EmailCode.Purpose.PASSWORD_RESET, data["code"])
            validate_password(data["new_password"], user=user)
        except CodeError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except DjangoValidationError as exc:
            return Response({"new_password": list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(data["new_password"])
        user.save(update_fields=["password"])
        # Revoke refresh tokens issued before the reset.
        for token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=token)
        log_action(user, "password_reset", user)
        return Response({"detail": "Your password has been reset. You can now sign in."})
