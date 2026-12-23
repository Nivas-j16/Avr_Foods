from django.conf import settings
from django.db import models


class EmailCode(models.Model):
    """
    A one-time verification code sent by email. Only an HMAC of the code is stored.
    Used for passwordless login and for password reset.
    """

    class Purpose(models.TextChoices):
        LOGIN = "login", "Sign in with email code"
        PASSWORD_RESET = "password_reset", "Password reset"
        SIGNUP = "signup", "Verify new account"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="email_codes")
    purpose = models.CharField(max_length=20, choices=Purpose.choices)
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "purpose", "created_at"])]
