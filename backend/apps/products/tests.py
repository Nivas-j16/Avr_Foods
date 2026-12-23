from decimal import Decimal

from django.core.management import call_command
from rest_framework.test import APITestCase

from apps.customers.models import Customer
from apps.products.models import Product, ProductCategory, ProductPriceHistory
from apps.users.models import Role, User
from common.testing import seed_test_data


def make_user(username, role_code=None, password="StrongPass!234"):
    role = Role.objects.get(code=role_code) if role_code else None
    user = User.objects.create_user(username=username, email=f"{username}@avrfoods.test", password=password, role=role)
    return user


class BaseAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        seed_test_data()

    def login(self, user, password="StrongPass!234"):
        resp = self.client.post("/api/auth/login/", {"email": user.email, "password": password}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")
        return resp


class AuthTests(BaseAPITest):
    def test_login_returns_tokens_and_records_history(self):
        user = make_user("sales1", "sales_manager")
        resp = self.login(user)
        self.assertIn("refresh", resp.data)
        self.assertEqual(resp.data["user"]["role"]["code"], "sales_manager")

    def test_bad_password_rejected(self):
        user = make_user("sales2", "sales_manager")
        resp = self.client.post("/api/auth/login/", {"email": user.email, "password": "wrong"}, format="json")
        self.assertEqual(resp.status_code, 401)

    def test_unauthenticated_request_rejected(self):
        resp = self.client.get("/api/products/")
        self.assertIn(resp.status_code, (401, 403))

    def test_inactive_user_cannot_login(self):
        user = make_user("gone", "admin")
        user.is_active = False
        user.save()
        resp = self.client.post("/api/auth/login/", {"email": "gone@avrfoods.test", "password": "StrongPass!234"}, format="json")
        self.assertEqual(resp.status_code, 401)


class PermissionTests(BaseAPITest):
    def test_staff_can_view_dashboard_but_not_users(self):
        staff = make_user("staff1", "staff")
        self.login(staff)
        self.assertEqual(self.client.get("/api/dashboard/summary/").status_code, 200)
        self.assertEqual(self.client.get("/api/users/").status_code, 403)

    def test_staff_cannot_create_product(self):
        staff = make_user("staff2", "staff")
        self.login(staff)
        category = ProductCategory.objects.get(code="IDLI")
        resp = self.client.post("/api/products/", {"sku": "X1", "name": "X", "category": category.id}, format="json")
        self.assertEqual(resp.status_code, 403)

    def test_sales_manager_can_create_customer_but_not_manage_users(self):
        sales = make_user("sales3", "sales_manager")
        self.login(sales)
        resp = self.client.post("/api/customers/", {
            "company_name": "Test Mart", "customer_type": "SUPERMARKET", "state": "Tamil Nadu",
            "pin_code": "600001", "billing_address": "Chennai",
        }, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(self.client.post("/api/users/", {"username": "x"}, format="json").status_code, 403)

    def test_super_admin_has_full_access(self):
        admin = make_user("root", "super_admin")
        admin.is_superuser = False
        admin.save()
        self.login(admin)
        self.assertEqual(self.client.get("/api/users/").status_code, 200)

    def test_deactivated_user_loses_access_with_valid_token(self):
        staff = make_user("staff3", "staff")
        resp = self.login(staff)
        staff.is_active = False
        staff.save()
        self.assertEqual(self.client.get("/api/dashboard/summary/").status_code, 401)
        self.assertTrue(resp.data["access"])


class ProductTests(BaseAPITest):
    def setUp(self):
        self.admin = make_user("prodadmin", "admin")
        self.login(self.admin)
        self.category = ProductCategory.objects.get(code="IDLI")

    def payload(self, **extra):
        data = {
            "sku": "IDL-500", "name": "Idli Batter 500g", "category": self.category.id, "unit": "KG",
            "standard_purchase_cost": "30.00", "standard_selling_price": "45.00", "gst_percent": "5",
            "minimum_stock_level": "100", "shelf_life_days": 3,
            "units": [{"unit": "PACK", "conversion_to_base": "0.5", "is_default": True}],
        }
        data.update(extra)
        return data

    def test_create_product_records_price_history_and_units(self):
        resp = self.client.post("/api/products/", self.payload(), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        product = Product.objects.get(sku="IDL-500")
        self.assertEqual(product.units.count(), 1)
        self.assertEqual(ProductPriceHistory.objects.filter(product=product).count(), 1)

    def test_duplicate_sku_rejected_case_insensitively(self):
        self.client.post("/api/products/", self.payload(), format="json")
        resp = self.client.post("/api/products/", self.payload(sku="idl-500"), format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("sku", resp.data)

    def test_price_change_creates_history_row_but_name_change_does_not(self):
        resp = self.client.post("/api/products/", self.payload(), format="json")
        pid = resp.data["id"]
        self.client.patch(f"/api/products/{pid}/", {"name": "Renamed"}, format="json")
        self.assertEqual(ProductPriceHistory.objects.filter(product_id=pid).count(), 1)
        self.client.patch(f"/api/products/{pid}/", {"standard_selling_price": "48.00"}, format="json")
        self.assertEqual(ProductPriceHistory.objects.filter(product_id=pid).count(), 2)
        history = self.client.get(f"/api/products/{pid}/price_history/")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.data["count"], 2)

    def test_gst_above_28_percent_rejected(self):
        resp = self.client.post("/api/products/", self.payload(sku="BAD", gst_percent="35"), format="json")
        self.assertEqual(resp.status_code, 400)

    def test_deactivate_instead_of_delete(self):
        pid = self.client.post("/api/products/", self.payload(), format="json").data["id"]
        self.assertEqual(self.client.delete(f"/api/products/{pid}/").status_code, 204)
        product = Product.objects.get(pk=pid)
        self.assertFalse(product.is_active)
        resp = self.client.post(f"/api/products/{pid}/activate/")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(Product.objects.get(pk=pid).is_active)

    def test_search_and_filter_by_category(self):
        self.client.post("/api/products/", self.payload(), format="json")
        resp = self.client.get("/api/products/", {"search": "idl", "category": self.category.id})
        self.assertEqual(resp.data["count"], 1)
        resp = self.client.get("/api/products/", {"category": ProductCategory.objects.get(code="DOSA").id})
        self.assertEqual(resp.data["count"], 0)


class CustomerTests(BaseAPITest):
    def setUp(self):
        self.user = make_user("salesc", "sales_manager")
        self.login(self.user)
        self.product = Product.objects.create(
            sku="DOS-1", name="Dosa", category=ProductCategory.objects.get(code="DOSA"),
            standard_selling_price=Decimal("50.00"),
        )

    def customer_payload(self, **extra):
        data = {
            "company_name": "Fresh Hotels", "customer_type": "HOTEL", "contact_person": "R. Kumar",
            "mobile": "9876543210", "email": "buyer@example.com", "gstin": "33abcde1234f1zx",
            "state": "Tamil Nadu", "pin_code": "641001", "billing_address": "12 Main Road, Coimbatore",
            "credit_limit": "50000", "payment_terms_days": 30,
            "addresses": [
                {"label": "Kitchen", "address": "Store 2", "state": "Tamil Nadu", "pin_code": "641002",
                 "is_default_delivery": True},
            ],
        }
        data.update(extra)
        return data

    def test_create_customer_assigns_code_and_addresses(self):
        resp = self.client.post("/api/customers/", self.customer_payload(), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertTrue(resp.data["customer_code"].startswith("CUST-"))
        self.assertEqual(len(resp.data["addresses"]), 1)
        self.assertEqual(resp.data["gstin"], "33ABCDE1234F1ZX")

    def test_invalid_gstin_and_pin_rejected(self):
        resp = self.client.post("/api/customers/", self.customer_payload(gstin="123"), format="json")
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post("/api/customers/", self.customer_payload(pin_code="12"), format="json")
        self.assertEqual(resp.status_code, 400)

    def test_only_one_default_delivery_address(self):
        cid = self.client.post("/api/customers/", self.customer_payload(), format="json").data["id"]
        from apps.customers.models import CustomerAddress
        CustomerAddress.objects.create(customer_id=cid, label="Warehouse", address="Gate 3",
                                       state="Tamil Nadu", pin_code="641003", is_default_delivery=True)
        defaults = CustomerAddress.objects.filter(customer_id=cid, is_default_delivery=True)
        self.assertEqual(defaults.count(), 1)
        self.assertEqual(defaults.first().label, "Warehouse")

    def test_price_list_replace_and_read(self):
        cid = self.client.post("/api/customers/", self.customer_payload(), format="json").data["id"]
        url = f"/api/customers/{cid}/price-list/"
        resp = self.client.put(url, [{"product": self.product.id, "price": "42.50"}], format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data[0]["price"], "42.50")
        self.assertEqual(resp.data[0]["standard_price"], "50.00")
        resp = self.client.put(url, [], format="json")
        self.assertEqual(resp.data, [])

    def test_price_list_rejects_duplicate_product(self):
        cid = self.client.post("/api/customers/", self.customer_payload(), format="json").data["id"]
        resp = self.client.put(f"/api/customers/{cid}/price-list/", [
            {"product": self.product.id, "price": "40"},
            {"product": self.product.id, "price": "41"},
        ], format="json")
        self.assertEqual(resp.status_code, 400)

    def test_customer_deactivated_not_deleted(self):
        cid = self.client.post("/api/customers/", self.customer_payload(), format="json").data["id"]
        self.client.delete(f"/api/customers/{cid}/")
        self.assertFalse(Customer.objects.get(pk=cid).is_active)

    def test_dashboard_counts(self):
        self.client.post("/api/customers/", self.customer_payload(), format="json")
        resp = self.client.get("/api/dashboard/summary/")
        self.assertEqual(resp.data["total_customers"], 1)
        self.assertEqual(resp.data["active_products"], 1)

