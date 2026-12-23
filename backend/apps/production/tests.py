from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.inventory import services as stock
from apps.inventory.models import FinishedGoodsStock, RawMaterialStock, StockMovement
from apps.production.models import ProductionBatch, ProductionPlan, RecipeItem
from apps.products.models import Product, ProductCategory
from apps.raw_materials.models import RawMaterial
from common.testing import BaseAPITest, make_user


class ProductionTestBase(BaseAPITest):
    def setUp(self):
        self.user = make_user("prod_mgr", "production_manager")
        self.login_as(self.user)
        self.product = Product.objects.create(
            sku="IDL-1", name="Idli batter 1 KG", category=ProductCategory.objects.get(code="IDLI"),
            unit="KG", standard_selling_price=Decimal("60"), shelf_life_days=3,
        )
        self.rice = RawMaterial.objects.create(code="RICE", name="Rice", category="RICE", unit="KG", purchase_rate=Decimal("50"))
        self.urad = RawMaterial.objects.create(code="URAD", name="Urad dal", category="PULSE", unit="KG", purchase_rate=Decimal("100"))
        RecipeItem.objects.create(product=self.product, raw_material=self.rice, quantity_per_unit=Decimal("0.6"))
        RecipeItem.objects.create(product=self.product, raw_material=self.urad, quantity_per_unit=Decimal("0.2"))
        self.wh = stock.default_warehouse()
        stock.move_raw(self.rice, self.wh, Decimal("100"), StockMovement.Type.ADJUSTMENT, notes="Opening stock")
        stock.move_raw(self.urad, self.wh, Decimal("50"), StockMovement.Type.ADJUSTMENT, notes="Opening stock")

    def raw_qty(self, material):
        return RawMaterialStock.objects.get(warehouse=self.wh, raw_material=material).quantity

    def create_batch(self, qty="10", **extra):
        body = {"product": self.product.pk, "planned_qty": qty, "manufacturing_date": timezone.localdate().isoformat()}
        body.update(extra)
        resp = self.client.post("/api/production/batches/", body, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        return resp.data

    def run_to_output(self, batch_id, actual="9", wastage="1"):
        self.client.post(f"/api/production/batches/{batch_id}/start/")
        self.client.post(f"/api/production/batches/{batch_id}/consumption/", {"lines": []}, format="json")
        return self.client.post(f"/api/production/batches/{batch_id}/output/", {
            "actual_qty": actual, "wastage_qty": wastage,
        }, format="json")


class ProductionWorkflowTests(ProductionTestBase):
    def test_full_workflow_adds_finished_goods_and_consumes_raw_material(self):
        batch = self.create_batch("10")
        self.assertTrue(batch["batch_number"].startswith(f"IDL-1-{timezone.localdate():%y%m%d}-"))
        self.assertEqual(batch["days_to_expiry"], 3)

        started = self.client.post(f"/api/production/batches/{batch['id']}/start/")
        self.assertEqual(started.data["status"], "IN_PROGRESS")
        # Planned requirement: rice 6.0, urad 2.0
        planned = {c["raw_material_code"]: c["planned_qty"] for c in started.data["consumption"]}
        self.assertEqual(planned, {"RICE": "6.000", "URAD": "2.000"})

        cons = self.client.post(f"/api/production/batches/{batch['id']}/consumption/", {
            "lines": [{"raw_material": self.rice.pk, "actual_qty": "6.5"}],
        }, format="json")
        self.assertEqual(cons.status_code, 200, cons.content)
        self.assertEqual(self.raw_qty(self.rice), Decimal("93.500"))
        self.assertEqual(self.raw_qty(self.urad), Decimal("48.000"))

        out = self.client.post(f"/api/production/batches/{batch['id']}/output/", {
            "actual_qty": "9", "wastage_qty": "1",
        }, format="json")
        self.assertEqual(out.data["status"], "QUALITY_CHECK")
        # Not available for stock yet
        self.assertFalse(FinishedGoodsStock.objects.filter(batch_id=batch["id"]).exists())

        self.assertEqual(self.client.post(f"/api/production/batches/{batch['id']}/complete/").status_code, 400)
        qc = self.client.post(f"/api/production/batches/{batch['id']}/quality/", {"passed": True}, format="json")
        self.assertEqual(qc.data["qc_status"], "PASSED")

        done = self.client.post(f"/api/production/batches/{batch['id']}/complete/")
        self.assertEqual(done.status_code, 200, done.content)
        self.assertEqual(done.data["status"], "COMPLETED")
        fg = FinishedGoodsStock.objects.get(batch_id=batch["id"], warehouse=self.wh)
        self.assertEqual(fg.quantity, Decimal("9"))
        self.assertTrue(StockMovement.objects.filter(
            batch_id=batch["id"], movement_type=StockMovement.Type.PRODUCTION_OUTPUT, quantity=Decimal("9")).exists())

    def test_consumption_recorded_only_once(self):
        batch = self.create_batch("5")
        self.client.post(f"/api/production/batches/{batch['id']}/start/")
        self.assertEqual(self.client.post(f"/api/production/batches/{batch['id']}/consumption/", {"lines": []}, format="json").status_code, 200)
        again = self.client.post(f"/api/production/batches/{batch['id']}/consumption/", {"lines": []}, format="json")
        self.assertEqual(again.status_code, 400)

    def test_output_needs_consumption_first(self):
        batch = self.create_batch("5")
        self.client.post(f"/api/production/batches/{batch['id']}/start/")
        resp = self.client.post(f"/api/production/batches/{batch['id']}/output/", {"actual_qty": "4"}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_start_blocked_when_raw_material_short(self):
        batch = self.create_batch("300")  # needs 180 kg rice, only 100 in stock
        resp = self.client.post(f"/api/production/batches/{batch['id']}/start/")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("raw_materials", resp.data)
        self.assertEqual(ProductionBatch.objects.get(pk=batch["id"]).status, "PLANNED")
        self.assertFalse(ProductionBatch.objects.get(pk=batch["id"]).consumption.exists())

    def test_failed_quality_rejects_batch_and_no_stock_added(self):
        batch = self.create_batch("5")
        self.run_to_output(batch["id"], actual="4", wastage="1")
        resp = self.client.post(f"/api/production/batches/{batch['id']}/quality/", {"passed": False, "notes": "Sour"}, format="json")
        self.assertEqual(resp.data["status"], "REJECTED")
        self.assertEqual(resp.data["qc_status"], "FAILED")
        self.assertEqual(self.client.post(f"/api/production/batches/{batch['id']}/complete/").status_code, 400)
        self.assertFalse(FinishedGoodsStock.objects.filter(batch_id=batch["id"]).exists())

    def test_plan_completes_when_output_reaches_planned_quantity(self):
        plan = self.client.post("/api/production/plans/", {
            "product": self.product.pk, "planned_qty": "9", "production_date": timezone.localdate().isoformat(),
        }, format="json").data
        batch = self.create_batch("9", plan=plan["id"])
        self.run_to_output(batch["id"], actual="9", wastage="0")
        self.client.post(f"/api/production/batches/{batch['id']}/quality/", {"passed": True}, format="json")
        self.client.post(f"/api/production/batches/{batch['id']}/complete/")
        self.assertEqual(ProductionPlan.objects.get(pk=plan["id"]).status, "COMPLETED")

    def test_only_planned_batches_can_be_cancelled(self):
        batch = self.create_batch("5")
        self.assertEqual(self.client.post(f"/api/production/batches/{batch['id']}/cancel/").data["status"], "CANCELLED")
        batch2 = self.create_batch("5")
        self.client.post(f"/api/production/batches/{batch2['id']}/start/")
        self.assertEqual(self.client.post(f"/api/production/batches/{batch2['id']}/cancel/").status_code, 400)

    def test_batch_numbers_are_sequential_per_day(self):
        first = self.create_batch("1")
        second = self.create_batch("1")
        self.assertNotEqual(first["batch_number"], second["batch_number"])
        self.assertTrue(first["batch_number"].endswith("-01"))
        self.assertTrue(second["batch_number"].endswith("-02"))

    def test_product_without_shelf_life_cannot_be_produced(self):
        self.product.shelf_life_days = 0
        self.product.save()
        resp = self.client.post("/api/production/batches/", {
            "product": self.product.pk, "planned_qty": "5", "manufacturing_date": timezone.localdate().isoformat(),
        }, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_requirements_endpoint_reports_shortage(self):
        plan = self.client.post("/api/production/plans/", {
            "product": self.product.pk, "planned_qty": "300", "production_date": timezone.localdate().isoformat(),
        }, format="json").data
        resp = self.client.get(f"/api/production/plans/{plan['id']}/requirements/")
        self.assertFalse(resp.data["can_start"])
        rice_line = next(l for l in resp.data["lines"] if l["code"] == "RICE")
        self.assertEqual(rice_line["shortage"], "80.000")

    def test_recipe_quantity_must_be_positive(self):
        resp = self.client.post("/api/production/recipes/", {
            "product": self.product.pk, "raw_material": self.rice.pk, "quantity_per_unit": "0",
        }, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_inventory_manager_cannot_run_production(self):
        self.login_as(make_user("inv_only", "inventory_manager"))
        resp = self.client.post("/api/production/batches/", {
            "product": self.product.pk, "planned_qty": "5", "manufacturing_date": timezone.localdate().isoformat(),
        }, format="json")
        self.assertEqual(resp.status_code, 403)


class FefoAndAdjustmentTests(ProductionTestBase):
    def make_completed(self, qty, days):
        batch = ProductionBatch.objects.create(
            batch_number=f"T-{qty}-{days}", product=self.product, planned_qty=qty, actual_qty=qty,
            manufacturing_date=timezone.localdate(), expiry_date=timezone.localdate() + timedelta(days=days),
            status="COMPLETED",
        )
        stock.move_fg(batch, self.wh, qty, StockMovement.Type.PRODUCTION_OUTPUT)
        return batch

    def test_fefo_uses_earliest_expiry_first_and_skips_expired(self):
        late = self.make_completed(10, 10)
        early = self.make_completed(10, 2)
        self.make_completed(10, -1)  # expired: never allocated
        plan = stock.allocate_fefo(self.product, 12)
        self.assertEqual(plan[0][0].batch_id, early.pk)
        self.assertEqual(plan[0][1], Decimal("10"))
        self.assertEqual(plan[1][0].batch_id, late.pk)
        self.assertEqual(plan[1][1], Decimal("2"))

    def test_fefo_refuses_when_only_expired_stock_remains(self):
        self.make_completed(10, -1)
        from rest_framework.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            stock.allocate_fefo(self.product, 1)

    def test_stock_cannot_go_negative(self):
        from rest_framework.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            stock.move_raw(self.rice, self.wh, Decimal("-500"), StockMovement.Type.ADJUSTMENT)
        self.assertEqual(self.raw_qty(self.rice), Decimal("100"))

    def test_adjustment_api_and_wastage_must_be_negative(self):
        self.login_as(make_user("inv_mgr_adj", "inventory_manager"))
        ok = self.client.post("/api/inventory/adjust/", {
            "item_kind": "RM", "raw_material": self.rice.pk, "warehouse": self.wh.pk,
            "quantity": "-2", "movement_type": "WASTAGE", "notes": "Spilled",
        }, format="json")
        self.assertEqual(ok.status_code, 201, ok.content)
        self.assertEqual(self.raw_qty(self.rice), Decimal("98"))
        bad = self.client.post("/api/inventory/adjust/", {
            "item_kind": "RM", "raw_material": self.rice.pk, "warehouse": self.wh.pk,
            "quantity": "2", "movement_type": "WASTAGE",
        }, format="json")
        self.assertEqual(bad.status_code, 400)

    def test_transfer_conserves_total_stock(self):
        from apps.inventory.models import Warehouse
        other = Warehouse.objects.create(code="COLD", name="Cold room")
        self.login_as(make_user("inv_mgr_tr", "inventory_manager"))
        resp = self.client.post("/api/inventory/transfer/", {
            "item_kind": "RM", "raw_material": self.rice.pk, "from_warehouse": self.wh.pk,
            "to_warehouse": other.pk, "quantity": "30",
        }, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        total = sum(b.quantity for b in RawMaterialStock.objects.filter(raw_material=self.rice))
        self.assertEqual(total, Decimal("100"))
        self.assertEqual(RawMaterialStock.objects.get(warehouse=other, raw_material=self.rice).quantity, Decimal("30"))

    def test_transfer_to_same_warehouse_rejected(self):
        self.login_as(make_user("inv_mgr_same", "inventory_manager"))
        resp = self.client.post("/api/inventory/transfer/", {
            "item_kind": "RM", "raw_material": self.rice.pk, "from_warehouse": self.wh.pk,
            "to_warehouse": self.wh.pk, "quantity": "1",
        }, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_summary_flags_low_raw_material_and_expiring_batches(self):
        self.rice.minimum_stock_level = Decimal("150")
        self.rice.save()
        self.make_completed(5, 1)
        resp = self.client.get("/api/inventory/summary/")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(any(l["code"] == "RICE" for l in resp.data["low_raw_materials"]))
        self.assertEqual(len(resp.data["expiring_batches"]), 1)

    def test_movement_ledger_filters_consumption_history(self):
        batch = self.create_batch("5")
        self.run_to_output(batch["id"], actual="4", wastage="0")
        resp = self.client.get("/api/inventory/movements/", {
            "raw_material": self.rice.pk, "movement_type": "PRODUCTION_CONSUMPTION",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 1)

    def test_staff_cannot_view_inventory(self):
        self.login_as(make_user("staff_inv", "staff"))
        self.assertEqual(self.client.get("/api/inventory/raw-materials/").status_code, 403)
