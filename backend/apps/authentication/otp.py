import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import EmailCode

RESEND_COOLDOWN = timedelta(seconds=60)

PURPOSE_SUBJECT = {
    EmailCode.Purpose.LOGIN: "Your AVR Foods sign-in code",
    EmailCode.Purpose.PASSWORD_RESET: "Your AVR Foods password reset code",
    EmailCode.Purpose.SIGNUP: "Verify your AVR Foods account",
}


class CodeError(Exception):
    """Raised when a code cannot be used. The message is safe to show to the user."""


def _hash(user_id, purpose, code):
    message = f"{user_id}:{purpose}:{code}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def issue_code(user, purpose):
    """
    Create a new code, invalidate older unused codes for the same purpose and email it.
    Returns False (and sends nothing) if a code was issued within the cooldown window.
    """
    now = timezone.now()
    last = EmailCode.objects.filter(user=user, purpose=purpose).first()
    if last and now - last.created_at < RESEND_COOLDOWN:
        return False

    EmailCode.objects.filter(user=user, purpose=purpose, used_at__isnull=True).update(used_at=now)
    code = f"{secrets.randbelow(1_000_000):06d}"
    EmailCode.objects.create(
        user=user,
        purpose=purpose,
        code_hash=_hash(user.pk, purpose, code),
        expires_at=now + timedelta(minutes=settings.OTP_EXPIRY_MINUTES),
    )
    body = (
        f"Hello {user.first_name or user.username},\n\n"
        f"Your verification code is: {code}\n\n"
        f"It expires in {settings.OTP_EXPIRY_MINUTES} minutes. "
        "If you did not request this, you can ignore this email.\n\n"
        "AVR Foods"
    )
    send_mail(PURPOSE_SUBJECT[purpose], body, settings.DEFAULT_FROM_EMAIL, [user.email])
    return True


def verify_code(user, purpose, code):
    """Check a code. Consumes it on success. Raises CodeError otherwise."""
    now = timezone.now()
    generic = "The code is invalid or has expired."
    record = EmailCode.objects.filter(user=user, purpose=purpose, used_at__isnull=True).first()
    if record is None or record.expires_at < now:
        raise CodeError(generic)
    if record.attempts >= settings.OTP_MAX_ATTEMPTS:
        raise CodeError("Too many wrong attempts. Request a new code.")
    if not hmac.compare_digest(record.code_hash, _hash(user.pk, purpose, code.strip())):
        record.attempts += 1
        record.save(update_fields=["attempts"])
        raise CodeError(generic)
    record.used_at = now
    record.save(update_fields=["used_at"])
