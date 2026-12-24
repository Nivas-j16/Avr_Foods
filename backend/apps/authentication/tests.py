import re
from datetime import timedelta
from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.authentication.models import EmailCode
from apps.users.models import Role, User
from common.testing import PASSWORD, make_user, seed_test_data

EMAIL = "owner@avrfoods.test"


def code_from_outbox():
    body = mail.outbox[-1].body
    return re.search(r"code is: (\d{6})", body).group(1)


class EmailCodeTests(APITestCase):
    def setUp(self):
        cache.clear()
        # Throttle is tested separately; keep it out of the way for functional tests.
        self._rate = mock.patch.dict("rest_framework.throttling.SimpleRateThrottle.THROTTLE_RATES", {"otp": "1000/hour"})
        self._rate.start()
        self.addCleanup(self._rate.stop)
        from django.core.management import call_command
        seed_test_data()
        self.user = make_user("owner", "staff", email=EMAIL)

    def request(self, email, purpose):
        return self.client.post("/api/auth/otp/request/", {"email": email, "purpose": purpose}, format="json")

    def test_unknown_email_gets_same_response_and_no_email(self):
        resp = self.request("nobody@avrfoods.test", "login")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("If an account with this email exists", resp.data["detail"])
        self.assertEqual(len(mail.outbox), 0)

    def test_known_email_gets_code_by_email_and_it_is_not_stored_in_clear(self):
        self.assertEqual(self.request(EMAIL, "login").status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        code = code_from_outbox()
        record = EmailCode.objects.get(user=self.user, purpose="login")
        self.assertNotEqual(record.code_hash, code)
        self.assertEqual(len(record.code_hash), 64)

    def test_sign_in_with_code_returns_tokens(self):
        self.request(EMAIL, "login")
        resp = self.client.post("/api/auth/otp/login/", {"email": EMAIL, "code": code_from_outbox()}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertIn("access", resp.data)
        self.assertIn("refresh", resp.data)
        self.assertEqual(resp.data["user"]["username"], "owner")

    def test_code_cannot_be_reused(self):
        self.request(EMAIL, "login")
        code = code_from_outbox()
        self.assertEqual(self.client.post("/api/auth/otp/login/", {"email": EMAIL, "code": code}, format="json").status_code, 200)
        again = self.client.post("/api/auth/otp/login/", {"email": EMAIL, "code": code}, format="json")
        self.assertEqual(again.status_code, 400)

    def test_wrong_code_is_rejected_and_attempts_are_limited(self):
        self.request(EMAIL, "login")
        correct = code_from_outbox()
        wrong = "000000" if correct != "000000" else "111111"
        for _ in range(5):
            resp = self.client.post("/api/auth/otp/login/", {"email": EMAIL, "code": wrong}, format="json")
            self.assertEqual(resp.status_code, 400)
        locked = self.client.post("/api/auth/otp/login/", {"email": EMAIL, "code": correct}, format="json")
        self.assertEqual(locked.status_code, 400)
        self.assertIn("Too many wrong attempts", locked.data["detail"])

    def test_expired_code_rejected(self):
        self.request(EMAIL, "login")
        EmailCode.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        resp = self.client.post("/api/auth/otp/login/", {"email": EMAIL, "code": code_from_outbox()}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_resend_cooldown_prevents_spam(self):
        self.request(EMAIL, "login")
        self.request(EMAIL, "login")
        self.assertEqual(len(mail.outbox), 1)

    def test_new_code_invalidates_previous(self):
        self.request(EMAIL, "login")
        first = code_from_outbox()
        EmailCode.objects.update(created_at=timezone.now() - timedelta(minutes=5))
        self.request(EMAIL, "login")
        second = code_from_outbox()
        if first != second:
            resp = self.client.post("/api/auth/otp/login/", {"email": EMAIL, "code": first}, format="json")
            self.assertEqual(resp.status_code, 400)

    def test_inactive_user_gets_no_code(self):
        self.user.is_active = False
        self.user.save()
        self.request(EMAIL, "login")
        self.assertEqual(len(mail.outbox), 0)

    def test_password_reset_with_emailed_code(self):
        old_login = self.client.post("/api/auth/login/", {"email": EMAIL, "password": PASSWORD}, format="json")
        old_refresh = old_login.data["refresh"]

        self.request(EMAIL, "password_reset")
        code = code_from_outbox()
        new_password = "BrandNew!Pass99"
        resp = self.client.post("/api/auth/password/reset/", {
            "email": EMAIL, "code": code, "new_password": new_password,
        }, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)

        self.assertEqual(
            self.client.post("/api/auth/login/", {"email": EMAIL, "password": PASSWORD}, format="json").status_code,
            401,
        )
        self.assertEqual(
            self.client.post("/api/auth/login/", {"email": EMAIL, "password": new_password}, format="json").status_code,
            200,
        )
        # Sessions issued before the reset are revoked.
        refresh = self.client.post("/api/auth/refresh/", {"refresh": old_refresh}, format="json")
        self.assertEqual(refresh.status_code, 401)

    def test_reset_rejects_weak_password(self):
        self.request(EMAIL, "password_reset")
        resp = self.client.post("/api/auth/password/reset/", {
            "email": EMAIL, "code": code_from_outbox(), "new_password": "password",
        }, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_login_code_cannot_reset_password(self):
        self.request(EMAIL, "login")
        resp = self.client.post("/api/auth/password/reset/", {
            "email": EMAIL, "code": code_from_outbox(), "new_password": "BrandNew!Pass99",
        }, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_request_endpoint_is_rate_limited(self):
        with mock.patch.dict("rest_framework.throttling.SimpleRateThrottle.THROTTLE_RATES", {"otp": "2/hour"}):
            cache.clear()
            self.assertEqual(self.request("a@x.test", "login").status_code, 200)
            self.assertEqual(self.request("b@x.test", "login").status_code, 200)
            self.assertEqual(self.request("c@x.test", "login").status_code, 429)

class AccountTests(APITestCase):
    """No public sign-up: the first Super Admin comes from create_admin, the rest are added in Users."""

    def setUp(self):
        cache.clear()
        seed_test_data()
        self.admin = make_user("boss", "super_admin")
        token = self.client.post("/api/auth/login/", {"email": self.admin.email, "password": PASSWORD}, format="json").data["access"]
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + token)

    def add_user(self, **overrides):
        body = {"email": "Clerk@AVRfoods.test", "first_name": "Clerk", "last_name": "One", "password": "Another!Pass77"}
        body.update(overrides)
        return self.client.post("/api/users/", body, format="json")

    def test_public_signup_is_gone(self):
        self.client.credentials()
        for path in ("/api/auth/signup/", "/api/auth/signup/verify/", "/api/auth/signup/resend/"):
            self.assertEqual(self.client.post(path, {"email": "x@y.test"}, format="json").status_code, 404, path)

    def test_admin_adds_user_who_can_sign_in_as_super_admin(self):
        resp = self.add_user()
        self.assertEqual(resp.status_code, 201, resp.content)
        user = User.objects.get(email="clerk@avrfoods.test")
        self.assertEqual(user.role.code, "super_admin")
        self.assertTrue(user.is_active and user.email_verified)
        self.client.credentials()
        signed_in = self.client.post("/api/auth/login/", {"email": "clerk@avrfoods.test", "password": "Another!Pass77"}, format="json")
        self.assertEqual(signed_in.status_code, 200, signed_in.content)

    def test_new_user_needs_email_and_password(self):
        self.assertIn("password", self.add_user(password="").data)
        no_password = {"email": "p@avrfoods.test", "first_name": "P"}
        self.assertIn("password", self.client.post("/api/users/", no_password, format="json").data)
        self.assertIn("email", self.add_user(email="").data)
        self.assertIn("password", self.add_user(password="123").data)  # too weak

    def test_duplicate_email_rejected(self):
        self.assertEqual(self.add_user().status_code, 201)
        self.assertEqual(self.add_user(email="clerk@avrfoods.test").status_code, 400)

    def test_only_users_module_can_add_users(self):
        clerk = make_user("sales_add", "sales_manager")
        token = self.client.post("/api/auth/login/", {"email": clerk.email, "password": PASSWORD}, format="json").data["access"]
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + token)
        self.assertEqual(self.add_user().status_code, 403)

    def test_wrong_password_gets_generic_message(self):
        self.client.credentials()
        resp = self.client.post("/api/auth/login/", {"email": self.admin.email, "password": "wrong"}, format="json")
        self.assertEqual(resp.status_code, 401)
        self.assertNotIn("deactivated", str(resp.data))

    def test_deactivated_account_is_told_why_after_correct_password(self):
        user = make_user("gone", "super_admin")
        user.is_active = False
        user.save()
        self.client.credentials()
        resp = self.client.post("/api/auth/login/", {"email": "gone@avrfoods.test", "password": PASSWORD}, format="json")
        self.assertEqual(resp.status_code, 401)
        self.assertIn("deactivated", str(resp.data))

    def test_create_admin_makes_first_super_admin_once(self):
        from django.core.management import call_command
        env = {"ADMIN_EMAIL": "Owner@AVRfoods.test", "ADMIN_PASSWORD": "First!Admin!Pass1"}
        with mock.patch.dict("os.environ", env):
            call_command("create_admin", verbosity=0)
            call_command("create_admin", verbosity=0)  # second run does nothing
        owner = User.objects.get(email="owner@avrfoods.test")
        self.assertEqual(User.objects.filter(email="owner@avrfoods.test").count(), 1)
        self.assertEqual(owner.role.code, "super_admin")
        self.assertTrue(owner.check_password("First!Admin!Pass1"))

    def test_app_seed_creates_only_the_super_admin_role(self):
        from django.core.management import call_command
        Role.objects.exclude(code="super_admin").delete()
        call_command("seed_initial_data", verbosity=0)
        self.assertEqual(list(Role.objects.values_list("code", flat=True)), ["super_admin"])
