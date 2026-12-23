from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from common.models import TimeStampedModel


class ProductCategory(TimeStampedModel):
    code = models.SlugField(max_length=30, unique=True)
    name = models.CharField(max_length=100, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "product categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(TimeStampedModel):
    class Unit(models.TextChoices):
        KG = "KG", "Kilogram"
        PACK = "PACK", "Pack"
        BOX = "BOX", "Box"
        NOS = "NOS", "Numbers"

    sku = models.CharField("product code / SKU", max_length=40, unique=True)
    name = models.CharField(max_length=150)
    hsn_code = models.CharField("HSN code", max_length=8, blank=True, help_text="Needed on GST invoices.")
    category = models.ForeignKey(ProductCategory, on_delete=models.PROTECT, related_name="products")
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="products/", blank=True, null=True)
    unit = models.CharField(max_length=10, choices=Unit.choices, default=Unit.KG)
    standard_purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    standard_selling_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    gst_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("28"))],
        help_text="GST rate in percent (e.g. 5, 12, 18).",
    )
    minimum_stock_level = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    shelf_life_days = models.PositiveIntegerField(default=0, help_text="Days from manufacture to expiry.")
    storage_instructions = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["is_active", "category"])]

    def __str__(self):
        return f"{self.sku} - {self.name}"


class ProductUnit(TimeStampedModel):
    """Alternative selling units for a product (e.g. a Pack or Box), converted to the base unit."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="units")
    unit = models.CharField(max_length=10, choices=Product.Unit.choices)
    conversion_to_base = models.DecimalField(
        max_digits=12, decimal_places=3,
        help_text="How many base units (product.unit) one of this unit equals.",
    )
    is_default = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["product", "unit"], name="unique_product_unit"),
        ]

    def __str__(self):
        return f"{self.product.sku} {self.unit}"


class ProductPriceHistory(models.Model):
    """Append-only record of standard price/cost/GST changes."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="price_history")
    standard_purchase_cost = models.DecimalField(max_digits=12, decimal_places=2)
    standard_selling_price = models.DecimalField(max_digits=12, decimal_places=2)
    gst_percent = models.DecimalField(max_digits=5, decimal_places=2)
    effective_from = models.DateTimeField(auto_now_add=True)
    changed_by = models.ForeignKey(
        "users.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["-effective_from"]
