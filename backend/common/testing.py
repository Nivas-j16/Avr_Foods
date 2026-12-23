from django.core.management import call_command
from rest_framework.test import APITestCase

from apps.users.models import Role, User
from apps.users.roles import TEST_ROLE_PRESETS, apply_roles

PASSWORD = "StrongPass!234"


def seed_test_data():
    """App seed (Super Admin only) plus the narrower test roles that exercise the permission engine."""
    call_command("seed_initial_data", verbosity=0)
    apply_roles(TEST_ROLE_PRESETS)


def make_user(username, role_code=None, email="", password=PASSWORD):
    email = email or f"{username}@avrfoods.test"
    role = Role.objects.get(code=role_code) if role_code else None
    return User.objects.create_user(username=username, password=password, role=role, email=email)


class BaseAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        seed_test_data()

    def login_as(self, user, password=PASSWORD):
        resp = self.client.post("/api/auth/login/", {"email": user.email, "password": password}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")
        return resp

