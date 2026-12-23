from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.audit_logs.services import log_action
from apps.users.models import LoginHistory, User
from apps.users.serializers import RoleSerializer


def _client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class LoginSerializer(TokenObtainPairSerializer):
    """Sign in with email and password only. The internal username is looked up from the email."""

    email = serializers.EmailField(write_only=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields[self.username_field].required = False

    def validate(self, attrs):
        email = attrs.pop("email", "").strip()
        account = User.objects.filter(email__iexact=email).first() if email else None
        # Unknown emails fall through to the normal failure path with a value that matches no user.
        attrs[self.username_field] = account.username if account else (email or "-")
        try:
            data = super().validate(attrs)
        except Exception:
            LoginHistory.objects.create(
                username=attrs.get("username", "")[:150],
                success=False,
                ip_address=self.context.get("ip"),
                user_agent=self.context.get("user_agent", "")[:255],
            )
            # Tell a new user why they cannot sign in, but only after the password is confirmed.
            candidate = User.objects.filter(username=attrs.get("username", "")).first()
            if candidate is not None and candidate.check_password(attrs.get("password", "")):
                if not candidate.email_verified:
                    raise AuthenticationFailed("Verify your email first. Enter the code we emailed you.")
                if not candidate.is_active:
                    raise AuthenticationFailed("This account has been deactivated. Ask an administrator to reactivate it.")
            raise
        user = self.user
        LoginHistory.objects.create(
            user=user,
            username=user.username,
            success=True,
            ip_address=self.context.get("ip"),
            user_agent=self.context.get("user_agent", "")[:255],
        )
        data["user"] = {
            "id": user.id,
            "username": user.username,
            "full_name": user.get_full_name() or user.username,
            "role": RoleSerializer(user.role).data if user.role else None,
            "is_super_admin": user.is_super_admin,
        }
        return data


class LoginView(TokenObtainPairView):
    permission_classes = [AllowAny]
    serializer_class = LoginSerializer
    # Brute-force protection. throttle_scope only takes effect with ScopedRateThrottle.
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["ip"] = _client_ip(self.request)
        ctx["user_agent"] = self.request.META.get("HTTP_USER_AGENT", "")
        return ctx


class RefreshView(TokenRefreshView):
    permission_classes = [AllowAny]


class LogoutView(APIView):
    """Blacklists the refresh token so it cannot be reused."""

    permission_classes = [IsAuthenticated]

    class InputSerializer(serializers.Serializer):
        refresh = serializers.CharField()

    @extend_schema(request=InputSerializer, responses={205: None})
    def post(self, request):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            RefreshToken(serializer.validated_data["refresh"]).blacklist()
        except TokenError:
            return Response({"detail": "Token is invalid or already used."}, status=status.HTTP_400_BAD_REQUEST)
        log_action(request.user, "logout", request.user)
        return Response(status=status.HTTP_205_RESET_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: dict})
    def get(self, request):
        user: User = request.user
        return Response({
            "id": user.id,
            "username": user.username,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "phone": user.phone,
            "is_super_admin": user.is_super_admin,
            "role": RoleSerializer(user.role).data if user.role else None,
        })
