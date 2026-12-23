from django.conf import settings
from django.db import models, transaction
from django.db.models import F, Q

from common.models import TimeStampedModel


class Warehouse(TimeStampedModel):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    address = models.TextField(blank=True)
    is_default = models.BooleanField(default=False, help_text="Receipts and production output go here.")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"

    def save(self, *args, **kwargs):
        with transaction.atomic():
            super().save(*args, **kwargs)
            if self.is_default:
                Warehouse.objects.filter(is_default=True).exclude(pk=self.pk).update(is_default=False)


class RawMaterialStock(TimeStampedModel):
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name="raw_stock")
    raw_material = models.ForeignKey("raw_materials.RawMaterial", on_delete=models.PROTECT, related_name="stock_balances")
    quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["warehouse", "raw_material"], name="unique_raw_stock_per_warehouse"),
            models.CheckConstraint(check=Q(quantity__gte=0), name="raw_stock_non_negative"),
        ]


class FinishedGoodsStock(TimeStampedModel):
    """
    Stock of one production batch in one warehouse. Expiry comes from the batch.
    reserved_qty is stock promised to dispatches that have not yet left the warehouse.
    """

    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name="fg_stock")
    batch = models.ForeignKey("production.ProductionBatch", on_delete=models.PROTECT, related_name="stock_balances")
    quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    reserved_qty = models.DecimalField(max_digits=14, decimal_places=3, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["warehouse", "batch"], name="unique_fg_stock_per_batch_warehouse"),
            models.CheckConstraint(check=Q(quantity__gte=0), name="fg_stock_non_negative"),
            models.CheckConstraint(check=Q(reserved_qty__gte=0), name="fg_reserved_non_negative"),
            models.CheckConstraint(check=Q(reserved_qty__lte=F("quantity")), name="fg_reserved_within_stock"),
        ]

    @property
    def free_qty(self):
        return self.quantity - self.reserved_qty


class StockMovement(models.Model):
    """Append-only ledger. Every change to a stock balance creates a row here."""

    class ItemKind(models.TextChoices):
        RAW_MATERIAL = "RM", "Raw material"
        FINISHED_GOODS = "FG", "Finished goods"

    class Type(models.TextChoices):
        PURCHASE_INWARD = "PURCHASE_INWARD", "Purchase inward"
        PRODUCTION_CONSUMPTION = "PRODUCTION_CONSUMPTION", "Production consumption"
        PRODUCTION_OUTPUT = "PRODUCTION_OUTPUT", "Production output"
        DISPATCH = "DISPATCH", "Dispatch"
        ADJUSTMENT = "ADJUSTMENT", "Stock adjustment"
        WASTAGE = "WASTAGE", "Wastage"
        DAMAGE = "DAMAGE", "Damaged"
        TRANSFER_OUT = "TRANSFER_OUT", "Transfer out"
        TRANSFER_IN = "TRANSFER_IN", "Transfer in"
        RETURN_INWARD = "RETURN_INWARD", "Customer return"

    item_kind = models.CharField(max_length=2, choices=ItemKind.choices)
    raw_material = models.ForeignKey("raw_materials.RawMaterial", on_delete=models.PROTECT, null=True, blank=True, related_name="movements")
    batch = models.ForeignKey("production.ProductionBatch", on_delete=models.PROTECT, null=True, blank=True, related_name="movements")
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name="movements")
    quantity = models.DecimalField(max_digits=14, decimal_places=3, help_text="Signed: + inward, - outward.")
    movement_type = models.CharField(max_length=30, choices=Type.choices)
    reference = models.CharField(max_length=60, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["item_kind", "movement_type", "created_at"]),
            models.Index(fields=["raw_material", "created_at"]),
            models.Index(fields=["batch", "created_at"]),
        ]
