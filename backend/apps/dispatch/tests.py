from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.customers.models import Customer, CustomerAddress
from apps.dispatch.models import Dispatch
from apps.inventory import services as stock
from apps.inventory.models import FinishedGoodsStock, StockMovement
from apps.orders.models import SalesOrder, SalesOrderItem
from apps.production.models import ProductionBatch
from apps.products.models import Product, ProductCategory
from common.testing import BaseAPITest, make_user


class DispatchTestBase(BaseAPITest):
    def setUp(self):
        self.login_as(make_user("dispatcher", "dispatch_manager"))
        today = timezone.localdate()
        self.product = Product.objects.create(
            sku="IDL-1", name="Idli 1 KG", category=ProductCategory.objects.get(code="IDLI"),
            unit="KG", standard_selling_price=Decimal("50"), shelf_life_days=5,
        )
        self.wh = stock.default_warehouse()
        # Two completed batches: B1 expires first, B2 later.
        self.b1 = self.make_batch("B1", 6, expiry=today + timedelta(days=2))
        self.b2 = self.make_batch("B2", 10, expiry=today + timedelta(days=10))

        self.customer = Customer.objects.create(
            company_name="Fresh Mart", state="Tamil Nadu", pin_code="600001", billing_address="Chennai",
        )
        self.address = CustomerAddress.objects.create(
            customer=self.customer, label="Main store", address="Store 1, Anna Salai",
            state="Tamil Nadu", pin_code="600002", is_default_delivery=True,
        )
        self.order = SalesOrder.objects.create(customer=self.customer, status="CONFIRMED")
        self.order_item = SalesOrderItem.objects.create(
            order=self.order, product=self.product, unit="KG", quantity=Decimal("10"),
            unit_price=Decimal("50"), discount_percent=Decimal("0"), gross_amount=Decimal("500"),
            discount_amount=Decimal("0"), taxable_amount=Decimal("500"),
        )

    def make_batch(self, number, qty, expiry):
        batch = ProductionBatch.objects.create(
            batch_number=number, product=self.product, planned_qty=qty, actual_qty=qty,
            manufacturing_date=timezone.localdate(), expiry_date=expiry, status="COMPLETED",
        )
        stock.move_fg(batch, self.wh, qty, StockMovement.Type.PRODUCTION_OUTPUT)
        return batch

    def fg(self, batch):
        return FinishedGoodsStock.objects.get(batch=batch, warehouse=self.wh)

    def create_dispatch(self, qty, **extra):
        body = {
            "customer": self.customer.pk,
            "sales_order": self.order.pk,
            "vehicle_number": "TN 09 AB 1234",
            "driver_name": "Murugan",
            "driver_contact": "9876543210",
            "lines": [{"product": self.product.pk, "order_item": self.order_item.pk, "quantity": str(qty)}],
        }
        body.update(extra)
        resp = self.client.post("/api/dispatch/", body, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        return resp.data

    def act(self, dispatch_id, action, body=None):
        return self.client.post(f"/api/dispatch/{dispatch_id}/{action}/", body or {}, format="json")


class DispatchFlowTests(DispatchTestBase):
    def test_creation_allocates_earliest_expiry_first_and_reserves(self):
        d = self.create_dispatch(8)
        self.assertTrue(d["dispatch_number"].startswith("DP-"))
        self.assertEqual(d["status"], "PENDING")
        by_batch = {i["batch_number"]: Decimal(i["quantity"]) for i in d["items"]}
        self.assertEqual(by_batch, {"B1": Decimal("6"), "B2": Decimal("2")})
        self.assertEqual(self.fg(self.b1).reserved_qty, Decimal("6"))
        self.assertEqual(self.fg(self.b2).reserved_qty, Decimal("2"))
        # Stock is still in the warehouse until dispatched.
        self.assertEqual(self.fg(self.b1).quantity, Decimal("6"))
        self.assertEqual(d["delivery_address_text"], "Main store: Store 1, Anna Salai, Tamil Nadu - 600002")

    def test_cannot_dispatch_more_than_order_still_needs(self):
        resp = self.client.post("/api/dispatch/", {
            "customer": self.customer.pk, "sales_order": self.order.pk,
            "lines": [{"product": self.product.pk, "order_item": self.order_item.pk, "quantity": "11"}],
        }, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_reserved_stock_cannot_be_promised_twice(self):
        self.create_dispatch(8)
        # 16 in stock, 8 reserved: a direct dispatch of 9 must fail.
        resp = self.client.post("/api/dispatch/", {
            "customer": self.customer.pk,
            "lines": [{"product": self.product.pk, "quantity": "9"}],
        }, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_partial_then_full_dispatch_updates_order(self):
        first = self.create_dispatch(8)
        resp = self.act(first["id"], "dispatch")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data["status"], "DISPATCHED")
        self.order_item.refresh_from_db()
        self.assertEqual(self.order_item.qty_dispatched, Decimal("8"))
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "READY_FOR_DISPATCH")
        self.assertEqual(self.fg(self.b1).quantity, Decimal("0"))
        self.assertEqual(self.fg(self.b2).quantity, Decimal("8"))
        self.assertEqual(self.fg(self.b2).reserved_qty, Decimal("0"))
        self.assertTrue(StockMovement.objects.filter(movement_type="DISPATCH", reference=first["dispatch_number"]).exists())

        second = self.create_dispatch(2)
        self.act(second["id"], "dispatch")
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "DISPATCHED")

        self.assertEqual(self.act(second["id"], "in-transit").data["status"], "IN_TRANSIT")
        self.assertEqual(self.act(second["id"], "deliver").status_code, 400)  # needs received_by
        done = self.act(second["id"], "deliver", {"received_by": "Ravi (store)", "notes": "Counted"})
        self.assertEqual(done.data["status"], "DELIVERED")
        self.assertEqual(done.data["received_by"], "Ravi (store)")

        self.act(first["id"], "in-transit")
        self.act(first["id"], "deliver", {"received_by": "Ravi"})
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "DELIVERED")

    def test_expired_batch_blocked_at_dispatch(self):
        d = self.create_dispatch(3)
        ProductionBatch.objects.filter(pk=self.b1.pk).update(expiry_date=timezone.localdate() - timedelta(days=1))
        resp = self.act(d["id"], "dispatch")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("expired", str(resp.data))
        self.assertEqual(self.fg(self.b1).quantity, Decimal("6"))

    def test_failed_delivery_then_return_restores_stock_and_order(self):
        d = self.create_dispatch(8)
        self.act(d["id"], "dispatch")
        self.assertEqual(self.act(d["id"], "fail", {"reason": ""}).status_code, 400)
        failed = self.act(d["id"], "fail", {"reason": "Shop closed"})
        self.assertEqual(failed.data["status"], "FAILED_DELIVERY")

        ret = self.act(d["id"], "return", {"notes": "Brought back"})
        self.assertEqual(ret.data["status"], "RETURNED")
        self.assertEqual(self.fg(self.b1).quantity, Decimal("6"))
        self.assertEqual(self.fg(self.b2).quantity, Decimal("10"))
        self.order_item.refresh_from_db()
        self.assertEqual(self.order_item.qty_dispatched, Decimal("0"))
        self.assertTrue(StockMovement.objects.filter(movement_type="RETURN_INWARD").exists())

    def test_cancel_releases_reservation(self):
        d = self.create_dispatch(8)
        self.assertEqual(self.act(d["id"], "cancel").data["status"], "CANCELLED")
        self.assertEqual(self.fg(self.b1).reserved_qty, Decimal("0"))
        self.assertEqual(self.fg(self.b2).reserved_qty, Decimal("0"))

    def test_order_cannot_be_cancelled_while_dispatch_pending(self):
        self.create_dispatch(8)
        self.login_as(make_user("admin_cancel", "admin"))
        resp = self.client.post(f"/api/orders/{self.order.pk}/cancel/")
        self.assertEqual(resp.status_code, 400)

    def test_vehicle_details_editable_only_before_dispatch(self):
        d = self.create_dispatch(4)
        resp = self.client.patch(f"/api/dispatch/{d['id']}/", {"driver_name": "Kumar"}, format="json")
        self.assertEqual(resp.data["driver_name"], "Kumar")
        self.act(d["id"], "dispatch")
        resp = self.client.patch(f"/api/dispatch/{d['id']}/", {"driver_name": "Late"}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_batch_of_another_product_rejected(self):
        other = Product.objects.create(sku="DOS-1", name="Dosa", category=ProductCategory.objects.get(code="DOSA"), unit="KG", shelf_life_days=3)
        resp = self.client.post("/api/dispatch/", {
            "customer": self.customer.pk,
            "lines": [{"product": other.pk, "batch": self.b1.pk, "quantity": "1"}],
        }, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_challan_lists_batches_and_address(self):
        d = self.create_dispatch(8)
        resp = self.client.get(f"/api/dispatch/{d['id']}/challan/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["vehicle_number"], "TN 09 AB 1234")
        self.assertEqual(resp.data["total_quantity"], "8.000")
        self.assertEqual({l["batch_number"] for l in resp.data["lines"]}, {"B1", "B2"})

    def test_sales_manager_cannot_dispatch(self):
        self.login_as(make_user("sales_d", "sales_manager"))
        resp = self.client.get("/api/dispatch/")
        self.assertEqual(resp.status_code, 403)

    def test_dispatches_cannot_be_deleted(self):
        d = self.create_dispatch(2)
        self.assertEqual(self.client.delete(f"/api/dispatch/{d['id']}/").status_code, 400)
        self.assertTrue(Dispatch.objects.filter(pk=d["id"]).exists())
