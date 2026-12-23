from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from common.models import TimeStampedModel


class SalesOrder(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        CONFIRMED = "CONFIRMED", "Confirmed"
        PENDING_PRODUCTION = "PENDING_PRODUCTION", "Pending Production"
        IN_PRODUCTION = "IN_PRODUCTION", "In Production"
        READY_FOR_DISPATCH = "READY_FOR_DISPATCH", "Ready for Dispatch"
        DISPATCHED = "DISPATCHED", "Dispatched"
        DELIVERED = "DELIVERED", "Delivered"
        CANCELLED = "CANCELLED", "Cancelled"

    # Orders that can still be cancelled. Once production starts, cancellation needs a new process.
    CANCELLABLE = (Status.DRAFT, Status.CONFIRMED, Status.PENDING_PRODUCTION)
    OPEN = (Status.CONFIRMED, Status.PENDING_PRODUCTION, Status.IN_PRODUCTION, Status.READY_FOR_DISPATCH)

    order_number = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT, related_name="orders")
    delivery_address = models.ForeignKey(
        "customers.CustomerAddress", on_delete=models.PROTECT, null=True, blank=True, related_name="orders"
    )
    order_date = models.DateField(default=timezone.localdate)
    delivery_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    notes = models.TextField(blank=True)
    # Totals are stored as a snapshot when the order is saved. They exclude GST, which is added at invoicing.
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    discount_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    taxable_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-order_date", "-id"]
        indexes = [models.Index(fields=["status", "order_date"])]

    def __str__(self):
        return self.order_number or f"Draft #{self.pk}"

    @property
    def is_editable(self):
        return self.status == self.Status.DRAFT

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new and not self.order_number:
            self.order_number = f"SO-{self.pk:06d}"
            SalesOrder.objects.filter(pk=self.pk).update(order_number=self.order_number)


class SalesOrderItem(models.Model):
    order = models.ForeignKey(SalesOrder, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("products.Product", on_delete=models.PROTECT, related_name="order_items")
    unit = models.CharField(max_length=10)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    # Price is copied from the customer price list or the standard price when the order is saved.
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0"))
    gross_amount = models.DecimalField(max_digits=14, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2)
    taxable_amount = models.DecimalField(max_digits=14, decimal_places=2)
    # Progress is updated by Production (Phase 3) and Dispatch (Phase 4).
    qty_produced = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    qty_dispatched = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    # Quantity already on finalized invoices. Billing invoices only what has been dispatched.
    qty_invoiced = models.DecimalField(max_digits=12, decimal_places=3, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["order", "product"], name="unique_product_per_order"),
        ]

    @property
    def qty_remaining(self):
        return self.quantity - self.qty_dispatched
