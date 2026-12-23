from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from common.models import TimeStampedModel


class RecipeItem(TimeStampedModel):
    """Raw material needed per one base unit of a product (e.g. 0.6 KG rice per 1 KG idli batter)."""

    product = models.ForeignKey("products.Product", on_delete=models.CASCADE, related_name="recipe_items")
    raw_material = models.ForeignKey("raw_materials.RawMaterial", on_delete=models.PROTECT, related_name="recipe_items")
    quantity_per_unit = models.DecimalField(max_digits=12, decimal_places=4)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["product", "raw_material"], name="unique_recipe_item"),
            models.CheckConstraint(check=models.Q(quantity_per_unit__gt=0), name="recipe_quantity_positive"),
        ]
        ordering = ["raw_material__name"]

    def __str__(self):
        return f"{self.product.sku}: {self.raw_material.code} x {self.quantity_per_unit}"


class ProductionPlan(TimeStampedModel):
    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    plan_number = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    product = models.ForeignKey("products.Product", on_delete=models.PROTECT, related_name="production_plans")
    planned_qty = models.DecimalField(max_digits=12, decimal_places=3)
    production_date = models.DateField(default=timezone.localdate)
    expected_completion_date = models.DateField(null=True, blank=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNED)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        ordering = ["-production_date", "-id"]

    def __str__(self):
        return self.plan_number or f"Plan #{self.pk}"

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new and not self.plan_number:
            self.plan_number = f"PP-{self.pk:06d}"
            ProductionPlan.objects.filter(pk=self.pk).update(plan_number=self.plan_number)


class ProductionBatch(TimeStampedModel):
    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        QUALITY_CHECK = "QUALITY_CHECK", "Quality Check"
        COMPLETED = "COMPLETED", "Completed"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    class QCStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PASSED = "PASSED", "Passed"
        FAILED = "FAILED", "Failed"

    batch_number = models.CharField(max_length=40, unique=True)
    plan = models.ForeignKey(ProductionPlan, on_delete=models.SET_NULL, null=True, blank=True, related_name="batches")
    product = models.ForeignKey("products.Product", on_delete=models.PROTECT, related_name="batches")
    manufacturing_date = models.DateField(default=timezone.localdate)
    manufacturing_time = models.TimeField(null=True, blank=True)
    expiry_date = models.DateField()
    planned_qty = models.DecimalField(max_digits=12, decimal_places=3)
    actual_qty = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0"))
    wastage_qty = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0"))
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNED)
    qc_status = models.CharField(max_length=10, choices=QCStatus.choices, default=QCStatus.PENDING)
    qc_notes = models.TextField(blank=True)
    qc_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    qc_at = models.DateTimeField(null=True, blank=True)
    consumption_posted = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        ordering = ["-manufacturing_date", "-id"]
        indexes = [models.Index(fields=["status", "manufacturing_date"])]

    def __str__(self):
        return self.batch_number


class BatchConsumption(models.Model):
    batch = models.ForeignKey(ProductionBatch, on_delete=models.CASCADE, related_name="consumption")
    raw_material = models.ForeignKey("raw_materials.RawMaterial", on_delete=models.PROTECT, related_name="batch_consumption")
    planned_qty = models.DecimalField(max_digits=12, decimal_places=3)
    actual_qty = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0"))

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["batch", "raw_material"], name="unique_consumption_per_batch"),
        ]
