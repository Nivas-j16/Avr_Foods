from decimal import Decimal

from rest_framework import serializers

from apps.billing.models import Invoice
from apps.customers.models import Customer
from apps.suppliers.models import Supplier

from .models import Payment, PaymentAllocation, SupplierPayment
from .services import unallocated_amount


class AllocationInputSerializer(serializers.Serializer):
    invoice = serializers.PrimaryKeyRelatedField(queryset=Invoice.objects.all())
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0"))


class AllocationSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    invoice_id = serializers.IntegerField(source="invoice.id", read_only=True)

    class Meta:
        model = PaymentAllocation
        fields = ["id", "invoice_id", "invoice_number", "allocated_amount", "created_at"]


class PaymentSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.company_name", read_only=True)
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True)
    method_label = serializers.CharField(source="get_payment_method_display", read_only=True)
    recorded_by_name = serializers.CharField(source="recorded_by.username", read_only=True, default=None)
    unallocated = serializers.SerializerMethodField()
    allocations = AllocationSerializer(many=True, read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id", "payment_number", "customer", "customer_name", "customer_code", "payment_date",
            "payment_amount", "payment_method", "method_label", "reference_number", "notes",
            "recorded_by_name", "unallocated", "allocations", "is_void", "void_reason", "voided_at", "created_at",
        ]
        read_only_fields = fields

    def get_unallocated(self, obj) -> str:
        return str(unallocated_amount(obj))


class PaymentCreateSerializer(serializers.ModelSerializer):
    allocations = AllocationInputSerializer(many=True, required=False, default=list)

    class Meta:
        model = Payment
        fields = ["customer", "payment_date", "payment_amount", "payment_method", "reference_number", "notes", "allocations"]

    def validate_customer(self, value):
        if not Customer.objects.filter(pk=value.pk, is_active=True).exists():
            raise serializers.ValidationError("Customer is inactive.")
        return value

    def validate(self, attrs):
        for a in attrs.get("allocations", []):
            if a["invoice"].customer_id != attrs["customer"].pk:
                raise serializers.ValidationError({"allocations": "An invoice belongs to a different customer."})
        return attrs


class AllocateSerializer(serializers.Serializer):
    invoice = serializers.PrimaryKeyRelatedField(queryset=Invoice.objects.all())
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.01"))


class VoidSerializer(serializers.Serializer):
    reason = serializers.CharField()


class SupplierPaymentSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    supplier_code = serializers.CharField(source="supplier.code", read_only=True)
    method_label = serializers.CharField(source="get_payment_method_display", read_only=True)
    recorded_by_name = serializers.CharField(source="recorded_by.username", read_only=True, default=None)

    class Meta:
        model = SupplierPayment
        fields = [
            "id", "payment_number", "supplier", "supplier_name", "supplier_code", "payment_date",
            "payment_amount", "payment_method", "method_label", "reference_number", "notes",
            "recorded_by_name", "is_void", "void_reason", "created_at",
        ]
        read_only_fields = ["payment_number", "is_void", "void_reason", "created_at"]

    def validate_supplier(self, value):
        if not Supplier.objects.filter(pk=value.pk, is_active=True).exists():
            raise serializers.ValidationError("Supplier is inactive.")
        return value
