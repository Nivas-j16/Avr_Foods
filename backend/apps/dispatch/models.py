from django.conf import settings
from django.db import models
from django.utils import timezone

from common.models import TimeStampedModel


class Dispatch(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        READY = "READY", "Ready"
        DISPATCHED = "DISPATCHED", "Dispatched"
        IN_TRANSIT = "IN_TRANSIT", "In Transit"
        DELIVERED = "DELIVERED", "Delivered"
        FAILED_DELIVERY = "FAILED_DELIVERY", "Failed Delivery"
        RETURNED = "RETURNED", "Returned"
        CANCELLED = "CANCELLED", "Cancelled"

    # Stock is reserved while pending or ready; it leaves the warehouse when dispatched.
    RESERVING = (Status.PENDING, Status.READY)
    # Goods are out of the warehouse and not yet confirmed delivered.
    ON_ROAD = (Status.DISPATCHED, Status.IN_TRANSIT, Status.FAILED_DELIVERY)

    dispatch_number = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT, related_name="dispatches")
    sales_order = models.ForeignKey("orders.SalesOrder", on_delete=models.PROTECT, null=True, blank=True, related_name="dispatches")
    delivery_address = models.ForeignKey("customers.CustomerAddress", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    # Snapshot so challans stay correct even if the customer edits their address later.
    delivery_address_text = models.TextField(blank=True)
    dispatch_date = models.DateField(default=timezone.localdate)
    vehicle_number = models.CharField(max_length=20, blank=True)
    driver_name = models.CharField(max_length=100, blank=True)
    driver_contact = models.CharField(max_length=15, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    dispatched_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    received_by = models.CharField(max_length=100, blank=True, help_text="Name of the person who signed for the goods.")
    delivery_notes = models.TextField(blank=True)
    failure_reason = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        ordering = ["-dispatch_date", "-id"]
        indexes = [models.Index(fields=["status", "dispatch_date"])]

    def __str__(self):
        return self.dispatch_number or f"Dispatch #{self.pk}"

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new and not self.dispatch_number:
            self.dispatch_number = f"DP-{self.pk:06d}"
            Dispatch.objects.filter(pk=self.pk).update(dispatch_number=self.dispatch_number)


class DispatchItem(models.Model):
    dispatch = models.ForeignKey(Dispatch, on_delete=models.CASCADE, related_name="items")
    order_item = models.ForeignKey("orders.SalesOrderItem", on_delete=models.PROTECT, null=True, blank=True, related_name="dispatch_items")
    product = models.ForeignKey("products.Product", on_delete=models.PROTECT, related_name="dispatch_items")
    batch = models.ForeignKey("production.ProductionBatch", on_delete=models.PROTECT, related_name="dispatch_items")
    warehouse = models.ForeignKey("inventory.Warehouse", on_delete=models.PROTECT, related_name="+")
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit = models.CharField(max_length=10)
