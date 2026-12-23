from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.billing import services as billing
from apps.billing.models import Invoice
from apps.customers.models import Customer
from apps.inventory import services as stock
from apps.inventory.models import StockMovement
from apps.payments import services as pay
from apps.payments.models import Payment
from apps.products.models import Product, ProductCategory
from apps.purchases import services as purchasing
from apps.purchases.models import PurchaseOrder, PurchaseOrderItem
from apps.raw_materials.models import RawMaterial
from apps.suppliers.models import Supplier
from common.testing import BaseAPITest, make_user


class PaymentTestBase(BaseAPITest):
    def setUp(self):
        self.user = make_user("accounts_p", "accounts_manager")
        self.login_as(self.user)
        self.product = Product.objects.create(
            sku="IDL-P", name="Idli", category=ProductCategory.objects.get(code="IDLI"), unit="KG",
            standard_selling_price=Decimal("100"), gst_percent=Decimal("0"), shelf_life_days=5,
        )
        self.customer = Customer.objects.create(company_name="Pay Mart", state="Tamil Nadu", pin_code="600001",
                                                billing_address="Chennai", payment_terms_days=15)
        self.other = Customer.objects.create(company_name="Other Mart", state="Tamil Nadu", pin_code="600002",
                                             billing_address="Chennai")

    def invoice(self, customer=None, qty="10", due_days_back=0, finalize=True):
        inv = billing.create_invoice(customer=customer or self.customer,
                                     lines=[{"product": self.product, "quantity": qty, "discount_percent": Decimal("0")}],
                                     user=self.user)
        if finalize:
            inv = billing.finalize(inv.pk, self.user)
        if due_days_back:
            Invoice.objects.filter(pk=inv.pk).update(due_date=timezone.localdate() - timedelta(days=due_days_back))
            inv.refresh_from_db()
        return inv

    def pay(self, amount, allocations=(), customer=None):
        return pay.record_payment(customer=customer or self.customer, payment_date=timezone.localdate(),
                                  amount=Decimal(amount), method="UPI", reference="UTR123",
                                  allocations=list(allocations), user=self.user)


class PaymentRuleTests(PaymentTestBase):
    def test_payment_split_across_invoices(self):
        a = self.invoice(qty="10")   # 1000
        b = self.invoice(qty="5")    # 500
        payment = self.pay("1200", [{"invoice": a, "amount": Decimal("1000")}, {"invoice": b, "amount": Decimal("200")}])
        a.refresh_from_db(); b.refresh_from_db()
        self.assertEqual(a.amount_paid, Decimal("1000"))
        self.assertEqual(a.payment_status, "PAID")
        self.assertEqual(b.amount_paid, Decimal("200"))
        self.assertEqual(b.payment_status, "PARTIALLY_PAID")
        self.assertEqual(pay.unallocated_amount(payment), Decimal("0"))
        self.assertTrue(payment.payment_number.startswith("PMT-"))

    def test_cannot_overpay_an_invoice(self):
        a = self.invoice(qty="10")
        with self.assertRaises(Exception) as ctx:
            self.pay("2000", [{"invoice": a, "amount": Decimal("1500")}])
        self.assertIn("outstanding", str(ctx.exception.detail))

    def test_allocations_cannot_exceed_payment(self):
        a = self.invoice(qty="10")
        with self.assertRaises(Exception):
            self.pay("500", [{"invoice": a, "amount": Decimal("600")}])

    def test_invoice_of_other_customer_rejected(self):
        foreign = self.invoice(customer=self.other)
        with self.assertRaises(Exception):
            self.pay("100", [{"invoice": foreign, "amount": Decimal("100")}])

    def test_draft_invoice_cannot_receive_payment(self):
        draft = self.invoice(finalize=False)
        with self.assertRaises(Exception):
            self.pay("100", [{"invoice": draft, "amount": Decimal("100")}])

    def test_unallocated_advance_then_auto_allocate_oldest_due_first(self):
        newer = self.invoice(qty="4")                        # due in 15 days
        older = self.invoice(qty="6", due_days_back=3)       # already due
        payment = self.pay("700")                           # advance, nothing allocated
        applied = pay.auto_allocate(payment.pk)
        self.assertEqual(applied[0]["invoice"], older.invoice_number)
        older.refresh_from_db(); newer.refresh_from_db()
        self.assertEqual(older.payment_status, "PAID")
        self.assertEqual(newer.amount_paid, Decimal("100"))

    def test_void_reverses_allocations_and_keeps_record(self):
        a = self.invoice(qty="10")
        payment = self.pay("1000", [{"invoice": a, "amount": Decimal("1000")}])
        self.assertEqual(self.client.post(f"/api/payments/customer-payments/{payment.pk}/void/", {"reason": " "}, format="json").status_code, 400)
        resp = self.client.post(f"/api/payments/customer-payments/{payment.pk}/void/", {"reason": "Bounced cheque"}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertTrue(resp.data["is_void"])
        a.refresh_from_db()
        self.assertEqual(a.amount_paid, Decimal("0"))
        self.assertEqual(a.payment_status, "UNPAID")
        self.assertEqual(self.client.post(f"/api/payments/customer-payments/{payment.pk}/void/", {"reason": "again"}, format="json").status_code, 400)
        self.assertTrue(Payment.objects.filter(pk=payment.pk).exists())

    def test_overdue_when_unpaid_after_due_date(self):
        late = self.invoice(qty="2", due_days_back=5)
        self.assertEqual(late.payment_status, "OVERDUE")
        self.pay("50", [{"invoice": late, "amount": Decimal("50")}])
        late.refresh_from_db()
        self.assertEqual(late.payment_status, "OVERDUE")  # still owing after due date

    def test_cannot_cancel_invoice_with_payment(self):
        a = self.invoice(qty="1")
        self.pay("100", [{"invoice": a, "amount": Decimal("100")}])
        with self.assertRaises(Exception):
            billing.cancel(a.pk, self.user, reason="mistake")

    def test_payment_api_and_staff_access(self):
        a = self.invoice(qty="3")
        resp = self.client.post("/api/payments/customer-payments/", {
            "customer": self.customer.pk, "payment_date": timezone.localdate().isoformat(),
            "payment_amount": "300", "payment_method": "BANK_TRANSFER", "reference_number": "NEFT-9",
            "allocations": [{"invoice": a.pk, "amount": "300"}],
        }, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.data["unallocated"], "0.00")
        self.login_as(make_user("sales_pay", "sales_manager"))
        self.assertEqual(self.client.get("/api/payments/customer-payments/").status_code, 403)


class LedgerAndBalanceTests(PaymentTestBase):
    def test_ledger_running_balance_matches_outstanding(self):
        a = self.invoice(qty="10")
        self.pay("400", [{"invoice": a, "amount": Decimal("400")}])
        self.invoice(qty="5")
        resp = self.client.get("/api/payments/customer-ledger/", {"customer": self.customer.pk})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["closing"], "1100.00")
        self.assertEqual(resp.data["outstanding"], "1100.00")
        # Same-day invoices are listed before the payment that day.
        self.assertEqual([r["kind"] for r in resp.data["rows"]], ["INVOICE", "INVOICE", "PAYMENT"])
        self.assertEqual(resp.data["rows"][-1]["balance"], "1100.00")

    def test_ledger_opening_balance_before_period(self):
        self.invoice(qty="10")
        later = timezone.localdate() + timedelta(days=1)
        resp = self.client.get("/api/payments/customer-ledger/", {
            "customer": self.customer.pk, "date_from": later.isoformat(),
        })
        self.assertEqual(resp.data["opening"], "1000.00")
        self.assertEqual(resp.data["rows"], [])

    def test_supplier_payable_counts_only_received_goods(self):
        supplier = Supplier.objects.create(name="Rice Co", state="TN", pin_code="600010", address="Madurai")
        rice = RawMaterial.objects.create(code="RICE-S", name="Rice", category="RICE", unit="KG",
                                          purchase_rate=Decimal("50"), gst_percent=Decimal("0"))
        wh = stock.default_warehouse()
        po = PurchaseOrder.objects.create(supplier=supplier, status="ORDERED")
        item = PurchaseOrderItem.objects.create(purchase_order=po, material=rice, unit="KG", quantity=Decimal("10"),
                                                rate=Decimal("50"), discount_percent=Decimal("0"), gst_percent=Decimal("0"),
                                                taxable_amount=Decimal("500"), gst_amount=Decimal("0"), line_total=Decimal("500"))
        self.assertEqual(pay.supplier_payable(supplier)["payable"], Decimal("0"))
        purchasing.receive_goods(po.pk, self.user, timezone.localdate(), "", [{"po_item": item.pk, "quantity": Decimal("4")}])
        self.assertEqual(pay.supplier_payable(supplier)["payable"], Decimal("200.00"))

        resp = self.client.post("/api/payments/supplier-payments/", {
            "supplier": supplier.pk, "payment_date": timezone.localdate().isoformat(),
            "payment_amount": "150", "payment_method": "CHEQUE", "reference_number": "CQ-77",
        }, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        balance = self.client.get("/api/payments/supplier-balance/", {"supplier": supplier.pk}).data
        self.assertEqual(balance["balance"], "50.00")
        voided = self.client.post(f"/api/payments/supplier-payments/{resp.data['id']}/void/", {"reason": "Wrong supplier"}, format="json")
        self.assertEqual(voided.status_code, 200)
        self.assertEqual(self.client.get("/api/payments/supplier-balance/", {"supplier": supplier.pk}).data["balance"], "200.00")
        self.assertTrue(StockMovement.objects.filter(movement_type="PURCHASE_INWARD").exists())
