from django.core.validators import RegexValidator
from django.db import models, transaction

from common.models import TimeStampedModel

gstin_validator = RegexValidator(
    regex=r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$",
    message="Enter a valid 15-character GSTIN.",
)
pin_validator = RegexValidator(regex=r"^\d{6}$", message="PIN code must be 6 digits.")
mobile_validator = RegexValidator(regex=r"^\d{10}$", message="Mobile number must be 10 digits.")


class Customer(TimeStampedModel):
    class CustomerType(models.TextChoices):
        SUPERMARKET = "SUPERMARKET", "Supermarket"
        RETAIL = "RETAIL", "Retail shop"
        HOTEL = "HOTEL", "Hotel / catering"
        DISTRIBUTOR = "DISTRIBUTOR", "Food distributor"
        WHOLESALER = "WHOLESALER", "Wholesaler"
        OTHER = "OTHER", "Other enterprise"

    customer_code = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    company_name = models.CharField(max_length=200)
    customer_type = models.CharField(max_length=20, choices=CustomerType.choices, default=CustomerType.OTHER)
    contact_person = models.CharField(max_length=100, blank=True)
    mobile = models.CharField(max_length=10, blank=True, validators=[mobile_validator])
    email = models.EmailField(blank=True)
    gstin = models.CharField("GSTIN", max_length=15, blank=True, validators=[gstin_validator])
    state = models.CharField(max_length=50)
    pin_code = models.CharField(max_length=6, validators=[pin_validator])
    billing_address = models.TextField()
    credit_limit = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    payment_terms_days = models.PositiveIntegerField(default=0, help_text="0 = payment on delivery.")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["company_name"]
        indexes = [models.Index(fields=["is_active", "customer_type"])]

    def __str__(self):
        return self.company_name

    def save(self, *args, **kwargs):
        # Assign a readable, unique customer ID after the primary key exists.
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new and not self.customer_code:
            self.customer_code = f"CUST-{self.pk:06d}"
            Customer.objects.filter(pk=self.pk).update(customer_code=self.customer_code)


class CustomerAddress(TimeStampedModel):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="addresses")
    label = models.CharField(max_length=100, help_text="e.g. Main store, Warehouse 2")
    address = models.TextField()
    state = models.CharField(max_length=50)
    pin_code = models.CharField(max_length=6, validators=[pin_validator])
    is_default_delivery = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_default_delivery", "label"]
        verbose_name_plural = "customer addresses"

    def __str__(self):
        return f"{self.customer.company_name} - {self.label}"

    def save(self, *args, **kwargs):
        with transaction.atomic():
            super().save(*args, **kwargs)
            if self.is_default_delivery:
                CustomerAddress.objects.filter(customer=self.customer).exclude(pk=self.pk).update(
                    is_default_delivery=False
                )


class CustomerPriceList(TimeStampedModel):
    """Customer-specific price. Overrides the product's standard selling price when present."""

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="price_list")
    product = models.ForeignKey("products.Product", on_delete=models.CASCADE, related_name="customer_prices")
    price = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["customer", "product"], name="unique_customer_product_price"),
        ]

    def __str__(self):
        return f"{self.customer} / {self.product.sku}: {self.price}"
