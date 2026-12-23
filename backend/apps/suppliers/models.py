from django.db import models

from apps.customers.models import gstin_validator, mobile_validator, pin_validator
from common.models import TimeStampedModel


class Supplier(TimeStampedModel):
    code = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=100, blank=True)
    mobile = models.CharField(max_length=10, blank=True, validators=[mobile_validator])
    email = models.EmailField(blank=True)
    gstin = models.CharField("GSTIN", max_length=15, blank=True, validators=[gstin_validator])
    address = models.TextField()
    state = models.CharField(max_length=50)
    pin_code = models.CharField(max_length=6, validators=[pin_validator])
    supplied_materials = models.TextField(blank=True, help_text="What this supplier provides.")
    payment_terms_days = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Readable code after the primary key exists, same pattern as customers.
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new and not self.code:
            self.code = f"SUP-{self.pk:06d}"
            Supplier.objects.filter(pk=self.pk).update(code=self.code)
