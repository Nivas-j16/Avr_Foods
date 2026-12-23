from decimal import Decimal

from apps.customers.models import Customer, CustomerAddress, CustomerPriceList
from apps.products.models import Product, ProductCategory
from apps.orders.models import SalesOrder
from common.testing import BaseAPITest, make_user


class OrderTests(BaseAPITest):
    def setUp(self):
        self.user = make_user("sales_orders", "sales_manager")
        self.login_as(self.user)
        category = ProductCategory.objects.get(code="IDLI")
        self.idli = Product.objects.create(
            sku="IDL-1", name="Idli 1kg", category=category, unit="KG",
            standard_selling_price=Decimal("100.00"),
        )
        self.dosa = Product.objects.create(
            sku="DOS-1", name="Dosa 1kg", category=category, unit="KG",
            standard_selling_price=Decimal("50.00"),
        )
        self.customer = Customer.objects.create(
            company_name="Mart", state="Tamil Nadu", pin_code="600001", billing_address="Chennai",
        )
        # Customer-specific price overrides standard price for idli only.
        CustomerPriceList.objects.create(customer=self.customer, product=self.idli, price=Decimal("90.00"))
        self.address = CustomerAddress.objects.create(
            customer=self.customer, label="Main", address="Store 1", state="Tamil Nadu", pin_code="600002",
        )
        self.other_customer = Customer.objects.create(
            company_name="Other", state="Kerala", pin_code="682001", billing_address="Kochi",
        )

    def payload(self, **extra):
        data = {
            "customer": self.customer.pk,
            "delivery_address": self.address.pk,
            "items": [
                {"product": self.idli.pk, "quantity": "10", "discount_percent": "10"},
                {"product": self.dosa.pk, "quantity": "2", "discount_percent": "0"},
            ],
        }
        data.update(extra)
        return data

    def test_customer_price_and_discount_applied(self):
        resp = self.client.post("/api/orders/", self.payload(), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        # Idli: 10 x 90 = 900, 10% off = 90, taxable 810. Dosa: 2 x 50 = 100.
        self.assertEqual(resp.data["subtotal"], "1000.00")
        self.assertEqual(resp.data["discount_total"], "90.00")
        self.assertEqual(resp.data["taxable_total"], "910.00")
        idli_line = next(l for l in resp.data["lines"] if l["product_sku"] == "IDL-1")
        self.assertEqual(idli_line["unit_price"], "90.00")
        self.assertEqual(idli_line["taxable_amount"], "810.00")
        self.assertEqual(resp.data["status"], "DRAFT")
        self.assertTrue(resp.data["order_number"].startswith("SO-"))

    def test_standard_price_used_without_override(self):
        resp = self.client.post("/api/orders/", self.payload(), format="json")
        dosa_line = next(l for l in resp.data["lines"] if l["product_sku"] == "DOS-1")
        self.assertEqual(dosa_line["unit_price"], "50.00")

    def test_delivery_address_must_belong_to_customer(self):
        other_address = CustomerAddress.objects.create(
            customer=self.other_customer, label="X", address="Y", state="Kerala", pin_code="682002",
        )
        resp = self.client.post("/api/orders/", self.payload(delivery_address=other_address.pk), format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("delivery_address", resp.data)

    def test_duplicate_product_rejected(self):
        payload = self.payload(items=[
            {"product": self.idli.pk, "quantity": "1"},
            {"product": self.idli.pk, "quantity": "2"},
        ])
        resp = self.client.post("/api/orders/", payload, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_order_needs_items_and_positive_quantity(self):
        self.assertEqual(self.client.post("/api/orders/", self.payload(items=[]), format="json").status_code, 400)
        bad = self.payload(items=[{"product": self.idli.pk, "quantity": "0"}])
        self.assertEqual(self.client.post("/api/orders/", bad, format="json").status_code, 400)

    def test_draft_can_be_edited_and_reprices(self):
        order_id = self.client.post("/api/orders/", self.payload(), format="json").data["id"]
        resp = self.client.patch(f"/api/orders/{order_id}/", {
            "items": [{"product": self.dosa.pk, "quantity": "4", "discount_percent": "0"}],
        }, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data["taxable_total"], "200.00")
        self.assertEqual(len(resp.data["lines"]), 1)

    def test_confirm_then_edit_is_blocked(self):
        order_id = self.client.post("/api/orders/", self.payload(), format="json").data["id"]
        resp = self.client.post(f"/api/orders/{order_id}/confirm/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["status"], "CONFIRMED")
        self.assertIsNotNone(resp.data["confirmed_at"])
        edit = self.client.patch(f"/api/orders/{order_id}/", {"notes": "change"}, format="json")
        self.assertEqual(edit.status_code, 400)

    def test_cannot_confirm_twice(self):
        order_id = self.client.post("/api/orders/", self.payload(), format="json").data["id"]
        self.client.post(f"/api/orders/{order_id}/confirm/")
        self.assertEqual(self.client.post(f"/api/orders/{order_id}/confirm/").status_code, 400)

    def test_cancel_allowed_until_production_starts(self):
        order_id = self.client.post("/api/orders/", self.payload(), format="json").data["id"]
        self.client.post(f"/api/orders/{order_id}/confirm/")
        self.assertEqual(self.client.post(f"/api/orders/{order_id}/cancel/").data["status"], "CANCELLED")

        order_id = self.client.post("/api/orders/", self.payload(), format="json").data["id"]
        SalesOrder.objects.filter(pk=order_id).update(status=SalesOrder.Status.IN_PRODUCTION)
        self.assertEqual(self.client.post(f"/api/orders/{order_id}/cancel/").status_code, 400)

    def test_only_drafts_can_be_deleted(self):
        order_id = self.client.post("/api/orders/", self.payload(), format="json").data["id"]
        self.client.post(f"/api/orders/{order_id}/confirm/")
        self.assertEqual(self.client.delete(f"/api/orders/{order_id}/").status_code, 400)

    def test_preview_prices_without_saving(self):
        before = SalesOrder.objects.count()
        resp = self.client.post("/api/orders/preview/", {
            "customer": self.customer.pk,
            "items": [{"product": self.idli.pk, "quantity": "10", "discount_percent": "10"}],
        }, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data["taxable_total"], "810.00")
        self.assertEqual(SalesOrder.objects.count(), before)

    def test_filter_by_status_and_search(self):
        self.client.post("/api/orders/", self.payload(), format="json")
        resp = self.client.get("/api/orders/", {"status": "DRAFT", "search": "Mart"})
        self.assertEqual(resp.data["count"], 1)
        resp = self.client.get("/api/orders/", {"status": "CONFIRMED"})
        self.assertEqual(resp.data["count"], 0)

    def test_sales_manager_only_sees_orders_module(self):
        staff = make_user("staff_orders", "staff")
        self.login_as(staff)
        self.assertEqual(self.client.get("/api/orders/").status_code, 403)
