from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.billing import services as billing
from apps.customers.models import Customer
from apps.payments import services as pay
from apps.products.models import Product, ProductCategory
from apps.reports.builders import CATALOGUE
from common.testing import BaseAPITest, make_user


class ReportTests(BaseAPITest):
    def setUp(self):
        self.user = make_user("reports_acct", "accounts_manager")
        self.login_as(self.user)
        self.product = Product.objects.create(
            sku="IDL-R", name="Idli", category=ProductCategory.objects.get(code="IDLI"), unit="KG",
            standard_selling_price=Decimal("100"), gst_percent=Decimal("18"), shelf_life_days=5,
        )
        self.customer = Customer.objects.create(company_name="Report Mart", state="Tamil Nadu", pin_code="600001",
                                                billing_address="Chennai", payment_terms_days=10)
        inv = billing.create_invoice(customer=self.customer, lines=[{"product": self.product, "quantity": "10",
                                                                     "discount_percent": Decimal("0")}], user=self.user)
        self.invoice = billing.finalize(inv.pk, self.user)

    def test_catalogue_lists_every_group(self):
        resp = self.client.get("/api/reports/catalog/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([g["key"] for g in resp.data], ["sales", "production", "inventory", "purchases", "finance"])
        total = sum(len(g["reports"]) for g in resp.data)
        self.assertEqual(total, sum(len(items) for _, _, items in CATALOGUE))

    def test_every_report_runs_as_json(self):
        """Smoke test: all reports return data without errors, even on a small dataset."""
        for _, _, items in CATALOGUE:
            for key, _, _, params in items:
                query = {"customer": self.customer.pk} if "customer" in params else {}
                if key == "finance-ledger":
                    query["customer"] = self.customer.pk
                resp = self.client.get(f"/api/reports/{key}/", query)
                self.assertEqual(resp.status_code, 200, f"{key}: {resp.content[:200]}")
                self.assertIn("columns", resp.data)
                self.assertIn("rows", resp.data)

    def test_sales_by_month_matches_invoice_total(self):
        resp = self.client.get("/api/reports/sales-period/", {"group": "month"})
        self.assertEqual(resp.data["rows"][0]["total"], str(self.invoice.grand_total))
        self.assertEqual(resp.data["totals"]["total"], str(self.invoice.grand_total))

    def test_outstanding_report_shows_unpaid_invoice_and_status(self):
        resp = self.client.get("/api/reports/sales-outstanding/")
        self.assertEqual(len(resp.data["rows"]), 1)
        self.assertEqual(resp.data["rows"][0]["balance"], str(self.invoice.grand_total))

    def test_customer_outstanding_after_payment(self):
        pay.record_payment(customer=self.customer, payment_date=timezone.localdate(), amount=Decimal("500"),
                           method="CASH", allocations=[{"invoice": self.invoice, "amount": Decimal("500")}], user=self.user)
        resp = self.client.get("/api/reports/finance-customer-outstanding/")
        row = resp.data["rows"][0]
        self.assertEqual(Decimal(row["outstanding"]), self.invoice.grand_total - Decimal("500"))

    def test_ledger_requires_customer(self):
        self.assertEqual(self.client.get("/api/reports/finance-ledger/").status_code, 400)
        resp = self.client.get("/api/reports/finance-ledger/", {"customer": self.customer.pk})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["rows"][0]["description"], "Opening balance")

    def test_gst_summary_splits_by_rate(self):
        resp = self.client.get("/api/reports/finance-gst/")
        row = resp.data["rows"][0]
        self.assertEqual(row["rate"], "18.00")
        self.assertEqual(row["taxable"], "1000.00")
        self.assertEqual(row["tax"], "180.00")

    def test_excel_and_pdf_exports(self):
        xlsx = self.client.get("/api/reports/sales-invoices/", {"export": "xlsx"})
        self.assertEqual(xlsx.status_code, 200)
        self.assertTrue(xlsx.content.startswith(b"PK"))  # xlsx is a zip container
        self.assertIn("attachment", xlsx["Content-Disposition"])
        pdf = self.client.get("/api/reports/sales-invoices/", {"export": "pdf"})
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_bad_parameters_rejected(self):
        self.assertEqual(self.client.get("/api/reports/sales-period/", {"date_from": "2026-13-01"}).status_code, 400)
        today = timezone.localdate()
        self.assertEqual(self.client.get("/api/reports/sales-period/", {
            "date_from": today.isoformat(), "date_to": (today - timedelta(days=1)).isoformat(),
        }).status_code, 400)
        self.assertEqual(self.client.get("/api/reports/sales-period/", {"group": "year"}).status_code, 400)
        self.assertEqual(self.client.get("/api/reports/nonsense/").status_code, 400)

    def test_inventory_movement_report(self):
        resp = self.client.get("/api/reports/inventory-movements/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("rows", resp.data)

    def test_staff_cannot_open_reports(self):
        self.login_as(make_user("staff_rep", "staff"))
        self.assertEqual(self.client.get("/api/reports/sales-period/").status_code, 403)
