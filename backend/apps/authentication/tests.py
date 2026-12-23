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

class SignupTests(APITestCase):
    def setUp(self):
        cache.clear()
        self._rate = mock.patch.dict("rest_framework.throttling.SimpleRateThrottle.THROTTLE_RATES", {"otp": "1000/hour"})
        self._rate.start()
        self.addCleanup(self._rate.stop)
        from django.core.management import call_command
        seed_test_data()

    def signup(self, **overrides):
        body = {
            "first_name": "New", "last_name": "Person",
            "email": "new.staff@avrfoods.test", "password": "BrandNew!Pass99", "confirm_password": "BrandNew!Pass99",
        }
        body.update(overrides)
        return self.client.post("/api/auth/signup/", body, format="json")

    def test_signup_creates_inactive_unverified_account_and_emails_code(self):
        resp = self.signup()
        self.assertEqual(resp.status_code, 201, resp.content)
        user = User.objects.get(email="new.staff@avrfoods.test")
        self.assertFalse(user.is_active)
        self.assertFalse(user.email_verified)
        self.assertIsNone(user.role)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Verify your AVR Foods account", mail.outbox[0].subject)

    def test_unverified_user_cannot_sign_in_and_is_told_why(self):
        self.signup()
        resp = self.client.post("/api/auth/login/", {"email": "new.staff@avrfoods.test", "password": "BrandNew!Pass99"}, format="json")
        self.assertEqual(resp.status_code, 401)
        self.assertIn("Verify your email", str(resp.data))

    def test_wrong_password_gets_generic_message_not_account_status(self):
        self.signup()
        resp = self.client.post("/api/auth/login/", {"email": "new.staff@avrfoods.test", "password": "wrong"}, format="json")
        self.assertEqual(resp.status_code, 401)
        self.assertNotIn("Verify", str(resp.data))

    def test_verified_signup_is_super_admin_and_signs_in_without_approval(self):
        self.signup()
        code = re.search(r"code is: (\d{6})", mail.outbox[-1].body).group(1)
        ok = self.client.post("/api/auth/signup/verify/", {"email": "new.staff@avrfoods.test", "code": code}, format="json")
        self.assertEqual(ok.status_code, 200, ok.content)
        self.assertIn("You can now sign in", str(ok.data))
        user = User.objects.get(email="new.staff@avrfoods.test")
        self.assertTrue(user.email_verified)
        self.assertTrue(user.is_active)
        self.assertEqual(user.role.code, "super_admin")

        signed_in = self.client.post("/api/auth/login/", {"email": "new.staff@avrfoods.test", "password": "BrandNew!Pass99"}, format="json")
        self.assertEqual(signed_in.status_code, 200, signed_in.content)
        self.assertEqual(signed_in.data["user"]["role"]["code"], "super_admin")
        self.assertTrue(user.has_module_action("users", "delete"))

    def test_deactivated_account_is_told_why_after_correct_password(self):
        user = make_user("gone", "super_admin")
        user.email_verified = True
        user.is_active = False
        user.save()
        resp = self.client.post("/api/auth/login/", {"email": "gone@avrfoods.test", "password": PASSWORD}, format="json")
        self.assertEqual(resp.status_code, 401)
        self.assertIn("deactivated", str(resp.data))

    def test_user_created_by_admin_defaults_to_super_admin(self):
        admin = make_user("boss", "super_admin")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + self.client.post(
            "/api/auth/login/", {"email": admin.email, "password": PASSWORD}, format="json").data["access"])
        resp = self.client.post("/api/users/", {"email": "Clerk@AVRfoods.test", "first_name": "Clerk", "password": "Another!Pass77"}, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(User.objects.get(email="clerk@avrfoods.test").role.code, "super_admin")

    def test_app_seed_creates_only_the_super_admin_role(self):
        from django.core.management import call_command
        Role.objects.exclude(code="super_admin").delete()
        call_command("seed_initial_data", verbosity=0)
        self.assertEqual(list(Role.objects.values_list("code", flat=True)), ["super_admin"])

    def test_wrong_code_rejected(self):
        self.signup()
        resp = self.client.post("/api/auth/signup/verify/", {"email": "new.staff@avrfoods.test", "code": "000000"}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(User.objects.get(email="new.staff@avrfoods.test").email_verified)

    def test_resend_code(self):
        self.signup()
        EmailCode.objects.update(created_at=timezone.now() - timedelta(minutes=5))
        self.client.post("/api/auth/signup/resend/", {"email": "new.staff@avrfoods.test"}, format="json")
        self.assertEqual(len(mail.outbox), 2)

    def test_duplicate_email_rejected(self):
        self.signup()
        self.assertEqual(self.signup().status_code, 400)

    def test_password_mismatch_rejected(self):
        resp = self.signup(confirm_password="Different!Pass99")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("confirm_password", resp.data)



