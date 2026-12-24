from decimal import Decimal

from rest_framework import serializers

from apps.customers.models import Customer, CustomerAddress
from apps.orders.models import SalesOrder, SalesOrderItem
from apps.products.models import Product

from .models import CompanySettings, Invoice, InvoiceEmail, InvoiceItem


class InvoiceLineInputSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.filter(is_active=True), required=False)
    sales_order_item = serializers.PrimaryKeyRelatedField(queryset=SalesOrderItem.objects.all(), required=False, allow_null=True)
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))
    discount_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal("0"), max_value=Decimal("100"), required=False, allow_null=True)

    def validate(self, attrs):
        if attrs.get("product") is None:
            if attrs.get("sales_order_item") is None:
                raise serializers.ValidationError("Give a product or an order line.")
            attrs["product"] = attrs["sales_order_item"].product
        return attrs


class InvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = [
            "id", "product", "sales_order_item", "product_sku", "product_name", "hsn_code", "unit", "quantity", "unit_price",
            "discount_percent", "gross_amount", "discount_amount", "taxable_amount", "gst_percent",
            "cgst_amount", "sgst_amount", "igst_amount", "line_total",
        ]
        read_only_fields = fields


class InvoiceEmailSerializer(serializers.ModelSerializer):
    sent_by_name = serializers.SerializerMethodField()

    class Meta:
        model = InvoiceEmail
        fields = ["id", "to", "cc", "sent_by_name", "sent_at"]

    def get_sent_by_name(self, obj) -> str:
        return obj.sent_by.get_full_name() or obj.sent_by.email if obj.sent_by else ""


class SendInvoiceEmailSerializer(serializers.Serializer):
    to = serializers.ListField(child=serializers.EmailField(), required=False, max_length=5)
    cc = serializers.ListField(child=serializers.EmailField(), required=False, max_length=5)
    message = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class InvoiceSerializer(serializers.ModelSerializer):
    customer = serializers.PrimaryKeyRelatedField(queryset=Customer.objects.all(), required=False)
    customer_name = serializers.CharField(source="customer.company_name", read_only=True)
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True)
    customer_email = serializers.EmailField(source="customer.email", read_only=True)
    sales_order = serializers.PrimaryKeyRelatedField(queryset=SalesOrder.objects.all(), required=False, allow_null=True)
    order_number = serializers.CharField(source="sales_order.order_number", read_only=True, default=None)
    # Input: which of the customer's addresses to ship to. Output of the address text is the snapshot field below.
    ship_to = serializers.PrimaryKeyRelatedField(queryset=CustomerAddress.objects.all(), required=False, allow_null=True, write_only=True)
    lines = InvoiceLineInputSerializer(many=True, write_only=True, required=False)
    items = InvoiceItemSerializer(many=True, read_only=True)
    balance_due = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    payment_status = serializers.CharField(read_only=True)
    emails = InvoiceEmailSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id", "invoice_number", "fy_label", "status", "payment_status", "invoice_date", "due_date",
            "customer", "customer_name", "customer_code", "customer_email", "sales_order", "order_number",
            "ship_to", "billing_name", "billing_address", "customer_gstin", "place_of_supply",
            "supply_type", "delivery_address", "terms", "subtotal", "discount_total",
            "taxable_total", "cgst_total", "sgst_total", "igst_total", "gst_total", "round_off",
            "grand_total", "amount_in_words", "amount_paid", "balance_due", "notes",
            "finalized_at", "cancelled_at", "cancel_reason", "emails", "items", "lines", "created_at", "updated_at",
        ]
        read_only_fields = [
            "invoice_number", "fy_label", "status", "due_date", "billing_name", "billing_address",
            "customer_gstin", "place_of_supply", "supply_type", "delivery_address", "terms",
            "subtotal", "discount_total", "taxable_total", "cgst_total", "sgst_total", "igst_total",
            "gst_total", "round_off", "grand_total", "amount_in_words", "amount_paid", "finalized_at",
            "cancelled_at", "cancel_reason", "created_at", "updated_at",
        ]

    def validate(self, attrs):
        if self.instance is None:
            if not attrs.get("lines"):
                raise serializers.ValidationError({"lines": "Add at least one product."})
            if attrs.get("customer") is None and attrs.get("sales_order") is None:
                raise serializers.ValidationError({"customer": "Choose a customer."})
            if attrs.get("customer") is None:
                attrs["customer"] = attrs["sales_order"].customer
        elif not self.instance.is_editable:
            raise serializers.ValidationError("Finalized invoices cannot be changed. Cancel and reissue instead.")
        return attrs


class FromOrderSerializer(serializers.Serializer):
    sales_order = serializers.PrimaryKeyRelatedField(queryset=SalesOrder.objects.all())


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField()


class CompanySettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanySettings
        fields = [
            "legal_name", "address", "state", "pin_code", "gstin", "phone", "email", "logo",
            "bank_name", "bank_account_number", "bank_ifsc", "bank_branch",
            "invoice_prefix", "financial_year_start_month", "invoice_terms", "invoice_footer",
            "signatory_name", "signatory_designation", "updated_at",
        ]
        read_only_fields = ["updated_at"]

    def validate_gstin(self, value):
        return value.strip().upper()

    def validate_invoice_prefix(self, value):
        value = value.strip().upper()
        if not value.isalnum():
            raise serializers.ValidationError("Use letters and digits only.")
        return value

    def validate_financial_year_start_month(self, value):
        if not 1 <= value <= 12:
            raise serializers.ValidationError("Enter a month from 1 to 12.")
        return value

    def to_internal_value(self, data):
        if hasattr(data, "copy") and isinstance(data.get("gstin"), str):
            data = data.copy()
            data["gstin"] = data["gstin"].strip().upper()
        return super().to_internal_value(data)
