from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from decimal import Decimal

from common.models import TimeStampedModel


class RawMaterial(TimeStampedModel):
    """
    Raw material and packaging master. Stock balances and batch tracking arrive in Phase 3.
    """

    class Category(models.TextChoices):
        RICE = "RICE", "Rice"
        PULSE = "PULSE", "Dal / pulses"
        SEED_SPICE = "SEED_SPICE", "Fenugreek / seeds / spices"
        SALT = "SALT", "Salt"
        OTHER_INGREDIENT = "OTHER_INGREDIENT", "Other ingredient"
        PACKAGING = "PACKAGING", "Packaging material"

    class Unit(models.TextChoices):
        KG = "KG", "Kilogram"
        LTR = "LTR", "Litre"
        NOS = "NOS", "Numbers"
        PACK = "PACK", "Pack"
        BOX = "BOX", "Box"

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=150)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER_INGREDIENT)
    unit = models.CharField(max_length=10, choices=Unit.choices, default=Unit.KG)
    purchase_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    gst_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("28"))],
    )
    minimum_stock_level = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.code} - {self.name}"
