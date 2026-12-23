from decimal import Decimal

from apps.purchases.models import PurchaseOrder
from apps.raw_materials.models import RawMaterial
from apps.suppliers.models import Supplier
from common.testing import BaseAPITest, make_user


class PurchaseTests(BaseAPITest):
    def setUp(self):
        self.user = make_user("purchase_user", "purchase_manager")
        self.login_as(self.user)
        self.supplier = Supplier.objects.create(
            name="Rice Traders", state="Tamil Nadu", pin_code="600010", address="Madurai",
        )
        self.rice = RawMaterial.objects.create(
            code="RICE-IDLI", name="Idli rice", category="RICE", unit="KG",
            purchase_rate=Decimal("50.00"), gst_percent=Decimal("5"),
        )
        self.dal = RawMaterial.objects.create(
            code="URAD", name="Urad dal", category="PULSE", unit="KG",
            purchase_rate=Decimal("100.00"), gst_percent=Decimal("0"),
        )

    def payload(self, **extra):
        data = {
            "supplier": self.supplier.pk,
            "items": [
                {"material": self.rice.pk, "quantity": "10"},
                {"material": self.dal.pk, "quantity": "5"},
            ],
        }
        data.update(extra)
        return data

    def create_ordered(self):
        po = self.client.post("/api/purchases/", self.payload(), format="json").data
        self.client.post(f"/api/purchases/{po['id']}/order/")
        return po

    def test_totals_with_gst_from_material(self):
        resp = self.client.post("/api/purchases/", self.payload(), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        # Rice: 10 x 50 = 500 + 5% GST (25). Dal: 5 x 100 = 500, no GST.
        self.assertEqual(resp.data["taxable_total"], "1000.00")
        self.assertEqual(resp.data["gst_total"], "25.00")
        self.assertEqual(resp.data["grand_total"], "1025.00")
        self.assertTrue(resp.data["po_number"].startswith("PO-"))
        self.assertEqual(resp.data["status"], "DRAFT")

    def test_supplier_rate_override_and_discount(self):
        resp = self.client.post("/api/purchases/", self.payload(items=[
            {"material": self.rice.pk, "quantity": "10", "rate": "40.00", "discount_percent": "10"},
        ]), format="json")
        # 10 x 40 = 400, 10% off = 360, GST 5% = 18.
        self.assertEqual(resp.data["taxable_total"], "360.00")
        self.assertEqual(resp.data["gst_total"], "18.00")

    def test_order_locks_editing(self):
        po = self.create_ordered()
        resp = self.client.patch(f"/api/purchases/{po['id']}/", {"notes": "x"}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_partial_then_full_receipt(self):
        po = self.create_ordered()
        rice_line = next(l for l in po["lines"] if l["material_code"] == "RICE-IDLI")
        dal_line = next(l for l in po["lines"] if l["material_code"] == "URAD")

        resp = self.client.post(f"/api/purchases/{po['id']}/receive/", {
            "lines": [{"po_item": rice_line["id"], "quantity": "4"}],
        }, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.data["purchase_order"]["status"], "PARTIALLY_RECEIVED")
        self.assertTrue(resp.data["receipt"]["grn_number"].startswith("GRN-"))

        over = self.client.post(f"/api/purchases/{po['id']}/receive/", {
            "lines": [{"po_item": rice_line["id"], "quantity": "7"}],
        }, format="json")
        self.assertEqual(over.status_code, 400)
        self.assertIn("lines", over.data)

        resp = self.client.post(f"/api/purchases/{po['id']}/receive/", {
            "lines": [
                {"po_item": rice_line["id"], "quantity": "6"},
                {"po_item": dal_line["id"], "quantity": "5"},
            ],
        }, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.data["purchase_order"]["status"], "RECEIVED")
        self.assertEqual(PurchaseOrder.objects.get(pk=po["id"]).status, "RECEIVED")

    def test_goods_receipt_increases_raw_material_stock(self):
        from apps.inventory import services as stock
        from apps.inventory.models import RawMaterialStock
        po = self.create_ordered()
        rice_line = next(l for l in po["lines"] if l["material_code"] == "RICE-IDLI")
        self.client.post(f"/api/purchases/{po['id']}/receive/", {
            "lines": [{"po_item": rice_line["id"], "quantity": "4"}],
        }, format="json")
        balance = RawMaterialStock.objects.get(warehouse=stock.default_warehouse(), raw_material=self.rice)
        self.assertEqual(balance.quantity, Decimal("4"))

    def test_receipt_rejected_for_draft(self):
        po = self.client.post("/api/purchases/", self.payload(), format="json").data
        resp = self.client.post(f"/api/purchases/{po['id']}/receive/", {
            "lines": [{"po_item": po["lines"][0]["id"], "quantity": "1"}],
        }, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_item_from_other_purchase_rejected(self):
        po1 = self.create_ordered()
        po2 = self.create_ordered()
        resp = self.client.post(f"/api/purchases/{po2['id']}/receive/", {
            "lines": [{"po_item": po1["lines"][0]["id"], "quantity": "1"}],
        }, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_cannot_cancel_after_receipt(self):
        po = self.create_ordered()
        self.client.post(f"/api/purchases/{po['id']}/receive/", {
            "lines": [{"po_item": po["lines"][0]["id"], "quantity": "1"}],
        }, format="json")
        self.assertEqual(self.client.post(f"/api/purchases/{po['id']}/cancel/").status_code, 400)

    def test_cancel_before_receipt(self):
        po = self.create_ordered()
        resp = self.client.post(f"/api/purchases/{po['id']}/cancel/")
        self.assertEqual(resp.data["status"], "CANCELLED")

    def test_inactive_material_not_purchasable(self):
        self.dal.is_active = False
        self.dal.save()
        resp = self.client.post("/api/purchases/", self.payload(), format="json")
        self.assertEqual(resp.status_code, 400)

    def test_supplier_deactivated_cannot_be_used(self):
        self.client.post(f"/api/suppliers/{self.supplier.pk}/deactivate/")
        resp = self.client.post("/api/purchases/", self.payload(), format="json")
        self.assertEqual(resp.status_code, 400)


class SupplierTests(BaseAPITest):
    def setUp(self):
        self.login_as(make_user("supplier_user", "purchase_manager"))

    def test_create_supplier_assigns_code_and_normalises_gstin(self):
        resp = self.client.post("/api/suppliers/", {
            "name": "Salt Co", "state": "Tamil Nadu", "pin_code": "600011", "address": "Salem",
            "gstin": "33abcde1234f1zx",
        }, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertTrue(resp.data["code"].startswith("SUP-"))
        self.assertEqual(resp.data["gstin"], "33ABCDE1234F1ZX")

    def test_delete_deactivates(self):
        s = Supplier.objects.create(name="Old", state="TN", pin_code="600012", address="A")
        self.assertEqual(self.client.delete(f"/api/suppliers/{s.pk}/").status_code, 204)
        s.refresh_from_db()
        self.assertFalse(s.is_active)

    def test_raw_material_code_unique(self):
        # Raw material master belongs to the inventory manager role.
        self.login_as(make_user("inv_user", "inventory_manager"))
        body = {"code": "salt", "name": "Salt", "category": "SALT", "unit": "KG", "purchase_rate": "10"}
        self.assertEqual(self.client.post("/api/raw-materials/", body, format="json").status_code, 201)
        self.assertEqual(self.client.post("/api/raw-materials/", body, format="json").status_code, 400)
