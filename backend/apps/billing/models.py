from datetime import date
from decimal import Decimal

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from common.models import TimeStampedModel


class CompanySettings(TimeStampedModel):
    """Singleton (always pk=1). Printed on invoices and challans."""

    legal_name = models.CharField(max_length=200, default="AVR Foods")
    address = models.TextField(blank=True)
    state = models.CharField(max_length=50, default="Tamil Nadu", help_text="Used to decide CGST+SGST vs IGST.")
    pin_code = models.CharField(max_length=6, blank=True)
    gstin = models.CharField("GSTIN", max_length=15, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    logo = models.ImageField(upload_to="company/", blank=True, null=True)

    bank_name = models.CharField(max_length=100, blank=True)
    bank_account_number = models.CharField(max_length=30, blank=True)
    bank_ifsc = models.CharField(max_length=11, blank=True)
    bank_branch = models.CharField(max_length=100, blank=True)

    invoice_prefix = models.CharField(max_length=10, default="AVR")
    financial_year_start_month = models.PositiveSmallIntegerField(default=4, help_text="4 = April (Indian FY).")
    invoice_terms = models.TextField(
        default="1. Goods once sold will not be taken back.\n2. Subject to local jurisdiction.",
    )
    invoice_footer = models.CharField(max_length=200, blank=True)
    signatory_name = models.CharField(max_length=100, blank=True)
    signatory_designation = models.CharField(max_length=100, blank=True)

    class Meta:
        verbose_name_plural = "company settings"

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)


def financial_year_label(on_date: date, start_month: int = 4) -> str:
    """Indian financial year, e.g. 2026-27 for dates from April 2026 to March 2027."""
    start_year = on_date.year if on_date.month >= start_month else on_date.year - 1
    return f"{start_year}-{str(start_year + 1)[-2:]}"


class InvoiceSequence(models.Model):
    """Last number used in a financial year. Locked while numbering, so numbers never repeat."""

    fy_label = models.CharField(max_length=9, unique=True)
    last_number = models.PositiveIntegerField(default=0)


class Invoice(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        FINALIZED = "FINALIZED", "Finalized"
        CANCELLED = "CANCELLED", "Cancelled"

    invoice_number = models.CharField(max_length=40, unique=True, null=True, blank=True, editable=False)
    fy_label = models.CharField(max_length=9, blank=True)
    invoice_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)

    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT, related_name="invoices")
    sales_order = models.ForeignKey("orders.SalesOrder", on_delete=models.PROTECT, null=True, blank=True, related_name="invoices")

    # Snapshots taken when the invoice is saved, so a finalized invoice never changes with the master data.
    billing_name = models.CharField(max_length=200)
    billing_address = models.TextField()
    customer_gstin = models.CharField(max_length=15, blank=True)
    place_of_supply = models.CharField(max_length=50)
    supply_type = models.CharField(max_length=5, choices=[("INTRA", "CGST + SGST"), ("INTER", "IGST")], default="INTRA")
    delivery_address = models.TextField(blank=True)
    terms = models.TextField(blank=True)

    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    discount_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    taxable_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    cgst_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    sgst_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    igst_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    gst_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    round_off = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    grand_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    amount_in_words = models.CharField(max_length=300, blank=True)

    # Updated by payment allocations (Phase 6). Zero until then.
    amount_paid = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    finalized_at = models.DateTimeField(null=True, blank=True)
    finalized_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    cancel_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-invoice_date", "-id"]
        indexes = [models.Index(fields=["status", "invoice_date"]), models.Index(fields=["customer", "invoice_date"])]

    def __str__(self):
        return self.invoice_number or f"Draft invoice #{self.pk}"

    @property
    def balance_due(self):
        return self.grand_total - self.amount_paid

    @property
    def payment_status(self):
        """Derived from amounts and due date. Overdue = still unpaid after the due date."""
        if self.status == self.Status.DRAFT:
            return "NOT_ISSUED"
        if self.status == self.Status.CANCELLED:
            return "CANCELLED"
        if self.amount_paid >= self.grand_total:
            return "PAID"
        if self.due_date is not None and self.due_date < timezone.localdate():
            return "OVERDUE"
        return "PARTIALLY_PAID" if self.amount_paid > 0 else "UNPAID"

    @property
    def is_editable(self):
        return self.status == self.Status.DRAFT

    @transaction.atomic
    def assign_number(self):
        """Give the next number in the financial year. Called once, when the invoice is finalized."""
        company = CompanySettings.load()
        fy = financial_year_label(self.invoice_date, company.financial_year_start_month)
        seq, _ = InvoiceSequence.objects.get_or_create(fy_label=fy)
        seq = InvoiceSequence.objects.select_for_update().get(pk=seq.pk)
        seq.last_number += 1
        seq.save(update_fields=["last_number"])
        self.fy_label = fy
        self.invoice_number = f"{company.invoice_prefix}/{fy}/{seq.last_number:04d}"


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="items")
    sales_order_item = models.ForeignKey("orders.SalesOrderItem", on_delete=models.PROTECT, null=True, blank=True, related_name="invoice_items")
    product = models.ForeignKey("products.Product", on_delete=models.PROTECT, related_name="invoice_items")
    product_sku = models.CharField(max_length=40)
    product_name = models.CharField(max_length=150)
    hsn_code = models.CharField(max_length=8, blank=True)
    unit = models.CharField(max_length=10)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0"))
    gross_amount = models.DecimalField(max_digits=14, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2)
    taxable_amount = models.DecimalField(max_digits=14, decimal_places=2)
    gst_percent = models.DecimalField(max_digits=5, decimal_places=2)
    cgst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    sgst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    igst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    line_total = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        ordering = ["id"]


class InvoiceEmail(models.Model):
    """One email of an invoice PDF to the customer. Kept as a sending history; the invoice itself never changes."""

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="emails")
    to = models.CharField(max_length=500, help_text="Comma-separated addresses.")
    cc = models.CharField(max_length=500, blank=True)
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-sent_at", "-id"]
