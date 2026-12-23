"""Cross-cutting checks: health endpoint, login rate limit, production settings guard."""
import os
import subprocess
import sys
from unittest import mock

from django.conf import settings
from django.core.cache import cache
from django.core.management import call_command
from rest_framework.test import APITestCase

from apps.users.models import User
from common.testing import BaseAPITest, make_user


class HealthTests(APITestCase):
    def test_health_is_public_and_reports_database(self):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data, {"status": "ok", "database": "ok"})


class LoginRateLimitTests(BaseAPITest):
    def test_repeated_failed_logins_are_throttled(self):
        make_user("target", "staff")
        cache.clear()
        with mock.patch.dict("rest_framework.throttling.SimpleRateThrottle.THROTTLE_RATES", {"login": "3/minute"}):
            codes = [
                self.client.post("/api/auth/login/", {"email": "target@avrfoods.test", "password": "wrong"}, format="json").status_code
                for _ in range(4)
            ]
        cache.clear()
        self.assertEqual(codes[:3], [401, 401, 401])
        self.assertEqual(codes[3], 429)


class CreateAdminCommandTests(BaseAPITest):
    def test_creates_super_admin_once_from_environment(self):
        env = {"ADMIN_EMAIL": "Owner@AVRFoods.test", "ADMIN_PASSWORD": "a-very-long-password-123"}
        with mock.patch.dict(os.environ, env):
            call_command("create_admin", verbosity=0)
            call_command("create_admin", verbosity=0)  # second run must not fail or duplicate
        users = User.objects.filter(email="owner@avrfoods.test")
        self.assertEqual(users.count(), 1)
        admin = users.first()
        self.assertTrue(admin.is_super_admin)
        self.assertTrue(admin.check_password("a-very-long-password-123"))

    def test_short_password_refused(self):
        from django.core.management.base import CommandError
        with mock.patch.dict(os.environ, {"ADMIN_EMAIL": "x@avrfoods.test", "ADMIN_PASSWORD": "short"}):
            with self.assertRaises(CommandError):
                call_command("create_admin", verbosity=0)


class ProductionSettingsTests(APITestCase):
    def test_debug_off_refuses_default_secret_key(self):
        """Starting with DEBUG off and no real secret key must fail loudly instead of running insecurely."""
        env = {k: v for k, v in os.environ.items() if k not in ("DJANGO_SECRET_KEY", "DJANGO_DEBUG")}
        env.update({"DJANGO_DEBUG": "0", "DJANGO_SECRET_KEY": "", "DJANGO_SETTINGS_MODULE": "config.settings"})
        # A .env file would supply a key, so point dotenv at a directory without one.
        code = (
            "import os, sys; sys.path.insert(0, os.getcwd());"
            "import dotenv; dotenv.load_dotenv = lambda *a, **k: False;"
            "import django; django.setup()"
        )
        result = subprocess.run([sys.executable, "-c", code], cwd=str(settings.BASE_DIR), env=env,
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", result.stderr)
