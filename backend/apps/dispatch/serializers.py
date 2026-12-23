from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from apps.customers.models import Customer, CustomerAddress
from apps.orders.models import SalesOrder, SalesOrderItem
from apps.products.models import Product
from apps.production.models import ProductionBatch

from .models import Dispatch, DispatchItem


class DispatchLineInputSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.filter(is_active=True), required=False)
    order_item = serializers.PrimaryKeyRelatedField(queryset=SalesOrderItem.objects.all(), required=False, allow_null=True)
    batch = serializers.PrimaryKeyRelatedField(queryset=ProductionBatch.objects.all(), required=False, allow_null=True)
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))

    def validate(self, attrs):
        if attrs.get("product") is None:
            if attrs.get("order_item") is None:
                raise serializers.ValidationError("Give a product or an order line.")
            attrs["product"] = attrs["order_item"].product
        return attrs


class DispatchItemSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)
    expiry_date = serializers.DateField(source="batch.expiry_date", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = DispatchItem
        fields = [
            "id", "order_item", "product", "product_sku", "product_name", "batch", "batch_number",
            "expiry_date", "warehouse_code", "quantity", "unit",
        ]
        read_only_fields = fields


class DispatchSerializer(serializers.ModelSerializer):
    customer = serializers.PrimaryKeyRelatedField(queryset=Customer.objects.filter(is_active=True))
    customer_name = serializers.CharField(source="customer.company_name", read_only=True)
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True)
    sales_order = serializers.PrimaryKeyRelatedField(queryset=SalesOrder.objects.all(), required=False, allow_null=True)
    order_number = serializers.CharField(source="sales_order.order_number", read_only=True, default=None)
    delivery_address = serializers.PrimaryKeyRelatedField(queryset=CustomerAddress.objects.all(), required=False, allow_null=True)
    items = DispatchItemSerializer(many=True, read_only=True)
    lines = DispatchLineInputSerializer(many=True, write_only=True, required=False)

    class Meta:
        model = Dispatch
        fields = [
            "id", "dispatch_number", "customer", "customer_name", "customer_code", "sales_order",
            "order_number", "delivery_address", "delivery_address_text", "dispatch_date",
            "vehicle_number", "driver_name", "driver_contact", "status", "dispatched_at",
            "delivered_at", "received_by", "delivery_notes", "failure_reason", "items", "lines",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "dispatch_number", "delivery_address_text", "status", "dispatched_at", "delivered_at",
            "received_by", "delivery_notes", "failure_reason", "created_at", "updated_at",
        ]

    def validate(self, attrs):
        if self.instance is None:
            if not attrs.get("lines"):
                raise serializers.ValidationError({"lines": "Add at least one product."})
            if attrs.get("delivery_address") and attrs["delivery_address"].customer_id != attrs["customer"].pk:
                raise serializers.ValidationError({"delivery_address": "This address belongs to another customer."})
            if attrs.get("dispatch_date") is None:
                attrs["dispatch_date"] = timezone.localdate()
        return attrs


class DispatchDetailsUpdateSerializer(serializers.Serializer):
    """Vehicle and driver details can change until the vehicle leaves."""

    dispatch_date = serializers.DateField(required=False)
    vehicle_number = serializers.CharField(required=False, allow_blank=True, max_length=20)
    driver_name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    driver_contact = serializers.CharField(required=False, allow_blank=True, max_length=15)


class DeliverySerializer(serializers.Serializer):
    received_by = serializers.CharField(max_length=100)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class FailSerializer(serializers.Serializer):
    reason = serializers.CharField()


class ReturnSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True, default="")
