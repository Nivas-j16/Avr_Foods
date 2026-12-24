from datetime import date
from decimal import Decimal

from django.utils import timezone

from apps.billing.calc import gst_split, invoice_totals, line_amounts
from apps.billing.models import CompanySettings, Invoice, financial_year_label
from apps.billing.pdf import fmt_money
from apps.billing.words import amount_in_words
from apps.customers.models import Customer, CustomerAddress, CustomerPriceList
from apps.inventory import services as stock
from apps.inventory.models import StockMovement
from apps.orders.models import SalesOrder, SalesOrderItem
from apps.production.models import ProductionBatch
from apps.products.models import Product, ProductCategory
from common.testing import BaseAPITest, make_user


class WordsAndMathTests(BaseAPITest):
    def test_amount_in_words_indian_system(self):
        self.assertEqual(amount_in_words(Decimal("12345.50")), "Rupees Twelve Thousand Three Hundred Forty Five and Fifty Paise Only")
        self.assertEqual(amount_in_words(Decimal("100000")), "Rupees One Lakh Only")
        self.assertEqual(amount_in_words(Decimal("10000000")), "Rupees One Crore Only")
        self.assertEqual(amount_in_words(Decimal("0.75")), "Rupees Zero and Seventy Five Paise Only")
        self.assertEqual(amount_in_words(Decimal("1180")), "Rupees One Thousand One Hundred Eighty Only")

    def test_indian_digit_grouping(self):
        self.assertEqual(fmt_money(Decimal("1234567.8")), "12,34,567.80")
        self.assertEqual(fmt_money(Decimal("999")), "999.00")
        self.assertEqual(fmt_money(Decimal("100000")), "1,00,000.00")

    def test_intra_state_gst_split_is_half_and_half(self):
        split = gst_split(Decimal("1000"), Decimal("18"), intra_state=True)
        self.assertEqual((split["cgst"], split["sgst"], split["igst"]), (Decimal("90.00"), Decimal("90.00"), Decimal("0")))

    def test_inter_state_gst_is_igst(self):
        split = gst_split(Decimal("1000"), Decimal("18"), intra_state=False)
        self.assertEqual(split["igst"], Decimal("180.00"))
        self.assertEqual(split["cgst"], Decimal("0"))

    def test_grand_total_rounded_to_rupee_with_round_off(self):
        line = line_amounts(Decimal("3"), Decimal("33.33"), Decimal("0"), Decimal("5"), intra_state=True)
        totals = invoice_totals([line])
        self.assertEqual(totals["taxable_total"], Decimal("99.99"))
        self.assertEqual(totals["grand_total"], Decimal("105.00"))
        self.assertEqual(totals["round_off"], Decimal("0.01"))

    def test_financial_year_label_april_to_march(self):
        self.assertEqual(financial_year_label(date(2026, 4, 1)), "2026-27")
        self.assertEqual(financial_year_label(date(2027, 3, 31)), "2026-27")
        self.assertEqual(financial_year_label(date(2027, 1, 15)), "2026-27")


class InvoiceTestBase(BaseAPITest):
    def setUp(self):
        self.user = make_user("acct", "accounts_manager")
        self.login_as(self.user)
        self.company = CompanySettings.load()
        self.company.state = "Tamil Nadu"
        self.company.gstin = "33ABCDE1234F1ZX"
        self.company.save()
        self.product = Product.objects.create(
            sku="IDL-1", name="Idli batter 1 KG", hsn_code="19019090", category=ProductCategory.objects.get(code="IDLI"),
            unit="KG", standard_selling_price=Decimal("100"), gst_percent=Decimal("18"), shelf_life_days=5,
        )
        self.local = Customer.objects.create(company_name="Local Mart", state="Tamil Nadu", pin_code="600001", billing_address="Chennai", gstin="33AAAAA1111A1ZX")
        self.remote = Customer.objects.create(company_name="Kerala Hotel", state="Kerala", pin_code="682001", billing_address="Kochi", payment_terms_days=30)
        CustomerAddress.objects.create(customer=self.local, label="Main", address="Store 1", state="Tamil Nadu", pin_code="600002", is_default_delivery=True)

    def create_direct(self, customer, qty="10", **extra):
        body = {"customer": customer.pk, "lines": [{"product": self.product.pk, "quantity": qty, "discount_percent": "0"}]}
        body.update(extra)
        resp = self.client.post("/api/billing/invoices/", body, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        return resp.data

    def finalize(self, invoice_id):
        resp = self.client.post(f"/api/billing/invoices/{invoice_id}/finalize/")
        self.assertEqual(resp.status_code, 200, resp.content)
        return resp.data


class InvoiceFlowTests(InvoiceTestBase):
    def test_draft_has_totals_but_no_number(self):
        inv = self.create_direct(self.local, "10")
        self.assertEqual(inv["status"], "DRAFT")
        self.assertIsNone(inv["invoice_number"])
        self.assertEqual(inv["taxable_total"], "1000.00")
        self.assertEqual(inv["cgst_total"], "90.00")
        self.assertEqual(inv["sgst_total"], "90.00")
        self.assertEqual(inv["igst_total"], "0.00")
        self.assertEqual(inv["grand_total"], "1180.00")
        self.assertEqual(inv["amount_in_words"], "Rupees One Thousand One Hundred Eighty Only")
        self.assertEqual(inv["supply_type"], "INTRA")
        self.assertEqual(inv["items"][0]["hsn_code"], "19019090")
        self.assertEqual(inv["delivery_address"], "Main: Store 1, Tamil Nadu - 600002")

    def test_out_of_state_customer_gets_igst(self):
        inv = self.create_direct(self.remote, "10")
        self.assertEqual(inv["supply_type"], "INTER")
        self.assertEqual(inv["igst_total"], "180.00")
        self.assertEqual(inv["cgst_total"], "0.00")

    def test_customer_price_list_used_on_direct_invoice(self):
        CustomerPriceList.objects.create(customer=self.local, product=self.product, price=Decimal("80"))
        inv = self.create_direct(self.local, "10")
        self.assertEqual(inv["items"][0]["unit_price"], "80.00")
        self.assertEqual(inv["taxable_total"], "800.00")

    def test_finalize_assigns_number_and_locks_invoice(self):
        inv = self.create_direct(self.local, "10")
        done = self.finalize(inv["id"])
        expected_fy = financial_year_label(timezone.localdate(), CompanySettings.load().financial_year_start_month)
        self.assertEqual(done["invoice_number"], f"AVR/{expected_fy}/0001")
        self.assertEqual(done["status"], "FINALIZED")
        self.assertEqual(done["due_date"], done["invoice_date"])  # Local Mart has 0 credit days

        self.assertEqual(self.client.patch(f"/api/billing/invoices/{inv['id']}/", {"notes": "x"}, format="json").status_code, 400)
        self.assertEqual(self.client.delete(f"/api/billing/invoices/{inv['id']}/").status_code, 400)
        self.assertEqual(self.client.post(f"/api/billing/invoices/{inv['id']}/finalize/").status_code, 400)

    def test_numbers_are_sequential_and_unique(self):
        first = self.finalize(self.create_direct(self.local)["id"])
        second = self.finalize(self.create_direct(self.remote)["id"])
        self.assertTrue(first["invoice_number"].endswith("/0001"))
        self.assertTrue(second["invoice_number"].endswith("/0002"))
        self.assertNotEqual(first["invoice_number"], second["invoice_number"])

    def test_draft_can_be_edited_and_deleted(self):
        inv = self.create_direct(self.local, "10")
        resp = self.client.patch(f"/api/billing/invoices/{inv['id']}/", {
            "lines": [{"product": self.product.pk, "quantity": "5"}],
        }, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data["taxable_total"], "500.00")
        self.assertEqual(self.client.delete(f"/api/billing/invoices/{inv['id']}/").status_code, 204)

    def test_cancel_requires_reason_keeps_record_and_number(self):
        done = self.finalize(self.create_direct(self.local)["id"])
        self.assertEqual(self.client.post(f"/api/billing/invoices/{done['id']}/cancel/", {"reason": " "}, format="json").status_code, 400)
        resp = self.client.post(f"/api/billing/invoices/{done['id']}/cancel/", {"reason": "Wrong customer"}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["status"], "CANCELLED")
        self.assertEqual(resp.data["invoice_number"], done["invoice_number"])
        self.assertEqual(resp.data["cancel_reason"], "Wrong customer")
        self.assertEqual(resp.data["grand_total"], "1180.00")

    def test_draft_cannot_be_cancelled(self):
        inv = self.create_direct(self.local)
        self.assertEqual(self.client.post(f"/api/billing/invoices/{inv['id']}/cancel/", {"reason": "x"}, format="json").status_code, 400)

    def test_pdf_downloads_for_draft_and_final(self):
        inv = self.create_direct(self.local)
        draft_pdf = self.client.get(f"/api/billing/invoices/{inv['id']}/pdf/")
        self.assertEqual(draft_pdf.status_code, 200)
        self.assertEqual(draft_pdf["Content-Type"], "application/pdf")
        self.assertTrue(draft_pdf.content.startswith(b"%PDF"))
        done = self.finalize(inv["id"])
        self.assertTrue(self.client.get(f"/api/billing/invoices/{done['id']}/pdf/").content.startswith(b"%PDF"))

    def test_pdf_renders_many_line_invoice_across_pages(self):
        from apps.billing.pdf import render_invoice_pdf
        lines = [{"product": self.product.pk, "quantity": "1", "discount_percent": "0"}]
        inv = self.create_direct(self.local)
        for n in range(60):
            p = Product.objects.create(sku=f"X-{n}", name=f"Product {n}", category=ProductCategory.objects.get(code="OTHER"),
                                       unit="PACK", standard_selling_price=Decimal("10"), gst_percent=Decimal("5"), shelf_life_days=2)
            lines.append({"product": p.pk, "quantity": "2"})
        resp = self.client.patch(f"/api/billing/invoices/{inv['id']}/", {"lines": lines}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        invoice = Invoice.objects.get(pk=inv["id"])
        self.assertEqual(invoice.items.count(), 61)
        pdf = render_invoice_pdf(invoice, CompanySettings.load())
        self.assertTrue(pdf.startswith(b"%PDF"))


class OrderInvoiceTests(InvoiceTestBase):
    def setUp(self):
        super().setUp()
        self.order = SalesOrder.objects.create(customer=self.local, status="DISPATCHED")
        self.item = SalesOrderItem.objects.create(
            order=self.order, product=self.product, unit="KG", quantity=Decimal("10"),
            unit_price=Decimal("100"), discount_percent=Decimal("0"), gross_amount=Decimal("1000"),
            discount_amount=Decimal("0"), taxable_amount=Decimal("1000"), qty_dispatched=Decimal("6"),
        )

    def test_from_order_invoices_only_dispatched_quantity(self):
        resp = self.client.post("/api/billing/invoices/from-order/", {"sales_order": self.order.pk}, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.data["items"][0]["quantity"], "6.000")
        self.assertEqual(resp.data["order_number"], self.order.order_number)

    def test_finalize_records_invoiced_quantity_and_blocks_double_billing(self):
        inv = self.client.post("/api/billing/invoices/from-order/", {"sales_order": self.order.pk}, format="json").data
        self.finalize(inv["id"])
        self.item.refresh_from_db()
        self.assertEqual(self.item.qty_invoiced, Decimal("6"))
        again = self.client.post("/api/billing/invoices/from-order/", {"sales_order": self.order.pk}, format="json")
        self.assertEqual(again.status_code, 400)

    def test_cancel_releases_invoiced_quantity(self):
        inv = self.client.post("/api/billing/invoices/from-order/", {"sales_order": self.order.pk}, format="json").data
        done = self.finalize(inv["id"])
        self.client.post(f"/api/billing/invoices/{done['id']}/cancel/", {"reason": "Re-issue"}, format="json")
        self.item.refresh_from_db()
        self.assertEqual(self.item.qty_invoiced, Decimal("0"))

    def test_draft_cannot_bill_more_than_dispatched(self):
        inv = self.client.post("/api/billing/invoices/from-order/", {"sales_order": self.order.pk}, format="json").data
        resp = self.client.patch(f"/api/billing/invoices/{inv['id']}/", {
            "lines": [{"product": self.product.pk, "sales_order_item": self.item.pk, "quantity": "7"}],
        }, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_order_without_dispatch_cannot_be_invoiced(self):
        other = SalesOrder.objects.create(customer=self.local, status="CONFIRMED")
        SalesOrderItem.objects.create(order=other, product=self.product, unit="KG", quantity=Decimal("3"),
                                      unit_price=Decimal("100"), discount_percent=Decimal("0"), gross_amount=Decimal("300"),
                                      discount_amount=Decimal("0"), taxable_amount=Decimal("300"))
        resp = self.client.post("/api/billing/invoices/from-order/", {"sales_order": other.pk}, format="json")
        self.assertEqual(resp.status_code, 400)


class BillingAccessTests(InvoiceTestBase):
    def test_sales_manager_cannot_issue_invoices(self):
        self.login_as(make_user("sales_bill", "sales_manager"))
        self.assertEqual(self.client.get("/api/billing/invoices/").status_code, 403)

    def test_only_admins_change_company_settings(self):
        self.assertEqual(self.client.get("/api/billing/company/").status_code, 403)
        self.login_as(make_user("adm_bill", "admin"))
        resp = self.client.patch("/api/billing/company/", {"invoice_prefix": "avr2", "bank_ifsc": "HDFC0001234"}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data["invoice_prefix"], "AVR2")
        self.assertEqual(self.client.get("/api/billing/company/").data["bank_ifsc"], "HDFC0001234")

    def test_invalid_fy_start_month_rejected(self):
        self.login_as(make_user("adm_bill2", "admin"))
        resp = self.client.patch("/api/billing/company/", {"financial_year_start_month": 13}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_dashboard_sales_follow_finalized_invoices(self):
        done = self.finalize(self.create_direct(self.local, "10")["id"])
        self.create_direct(self.remote, "10")  # draft: not sales yet
        summary = self.client.get("/api/dashboard/summary/").data
        self.assertEqual(summary["total_sales"], done["grand_total"])
        self.assertEqual(summary["today_sales"], done["grand_total"])
        self.assertEqual(summary["pending_invoices"], 1)
        self.assertEqual(summary["total_invoices"], 1)


class InvoiceEmailTests(InvoiceTestBase):
    def setUp(self):
        super().setUp()
        self.local.email = "Buyer@LocalMart.test"
        self.local.save()
        self.company.email = "accounts@avrfoods.test"
        self.company.phone = "98400 00000"
        self.company.save()

    def send(self, invoice_id, body=None):
        return self.client.post(f"/api/billing/invoices/{invoice_id}/email/", body or {}, format="json")

    def test_finalized_invoice_is_emailed_to_customer_with_pdf(self):
        from django.core import mail

        done = self.finalize(self.create_direct(self.local)["id"])
        resp = self.send(done["id"], {"message": "Thanks for the order."})
        self.assertEqual(resp.status_code, 200, resp.content)

        self.assertEqual(len(mail.outbox), 1)
        msg = mail.outbox[0]
        self.assertEqual(msg.to, ["buyer@localmart.test"])
        self.assertEqual(msg.reply_to, ["accounts@avrfoods.test"])
        self.assertIn(done["invoice_number"], msg.subject)
        self.assertIn("Thanks for the order.", msg.body)
        self.assertIn(fmt_money(Decimal(done["grand_total"])), msg.body)
        name, content, mimetype = msg.attachments[0]
        self.assertEqual(name, done["invoice_number"].replace("/", "-") + ".pdf")
        self.assertEqual(mimetype, "application/pdf")
        self.assertTrue(content.startswith(b"%PDF"))

        self.assertEqual(len(resp.data["emails"]), 1)
        self.assertEqual(resp.data["emails"][0]["to"], "buyer@localmart.test")

    def test_other_addresses_and_cc(self):
        from django.core import mail

        done = self.finalize(self.create_direct(self.local)["id"])
        resp = self.send(done["id"], {"to": ["owner@localmart.test"], "cc": ["owner@localmart.test", "Acc@LocalMart.test"]})
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(mail.outbox[0].to, ["owner@localmart.test"])
        self.assertEqual(mail.outbox[0].cc, ["acc@localmart.test"])  # duplicate of "to" dropped

    def test_draft_and_cancelled_invoices_are_not_emailed(self):
        from django.core import mail

        draft = self.create_direct(self.local)
        self.assertEqual(self.send(draft["id"]).status_code, 400)
        done = self.finalize(self.create_direct(self.local)["id"])
        self.client.post(f"/api/billing/invoices/{done['id']}/cancel/", {"reason": "Wrong rate"}, format="json")
        self.assertEqual(self.send(done["id"]).status_code, 400)
        self.assertEqual(len(mail.outbox), 0)

    def test_customer_without_email_needs_an_address(self):
        done = self.finalize(self.create_direct(self.remote)["id"])
        resp = self.send(done["id"])
        self.assertEqual(resp.status_code, 400)
        self.assertIn("to", resp.data)
        self.assertEqual(self.send(done["id"], {"to": ["not-an-email"]}).status_code, 400)

    def test_smtp_failure_is_reported_and_not_recorded(self):
        from unittest import mock

        done = self.finalize(self.create_direct(self.local)["id"])
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=OSError("connection refused")):
            resp = self.send(done["id"])
        self.assertEqual(resp.status_code, 502)
        self.assertEqual(self.client.get(f"/api/billing/invoices/{done['id']}/").data["emails"], [])

    def test_no_billing_access_cannot_email(self):
        done = self.finalize(self.create_direct(self.local)["id"])
        self.login_as(make_user("sales_mail", "sales_manager"))
        self.assertEqual(self.send(done["id"]).status_code, 403)
