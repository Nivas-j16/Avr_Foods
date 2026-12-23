import os

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.users.models import Role, User


class Command(BaseCommand):
    help = (
        "Create the first Super Admin from ADMIN_EMAIL and ADMIN_PASSWORD (environment variables). "
        "Safe to run on every deploy: does nothing if the account exists."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        email = (os.environ.get("ADMIN_EMAIL") or "").strip().lower()
        password = os.environ.get("ADMIN_PASSWORD") or ""
        if not email or not password:
            self.stdout.write("ADMIN_EMAIL / ADMIN_PASSWORD not set; skipping admin creation.")
            return
        if User.objects.filter(email__iexact=email).exists():
            self.stdout.write(f"Admin {email} already exists; nothing to do.")
            return
        if len(password) < 12:
            raise CommandError("ADMIN_PASSWORD must be at least 12 characters.")
        role = Role.objects.filter(code=Role.SUPER_ADMIN).first()
        if role is None:
            raise CommandError("Run seed_initial_data first so the Super Admin role exists.")
        user = User(username=email, email=email, first_name="Administrator", role=role,
                    is_superuser=True, is_staff=True, is_active=True, email_verified=True)
        user.set_password(password)
        user.save()
        self.stdout.write(self.style.SUCCESS(f"Created Super Admin {email}. Remove ADMIN_PASSWORD from the environment now."))
