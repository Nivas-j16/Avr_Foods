from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.customers.models import Customer, CustomerAddress
from apps.products.models import Product

from .models import SalesOrder, SalesOrderItem
from .pricing import price_lines


class OrderItemInputSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.filter(is_active=True))
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))
    discount_percent = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=Decimal("0"), max_value=Decimal("100"), default=Decimal("0")
    )


class OrderLineSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    qty_remaining = serializers.DecimalField(max_digits=12, decimal_places=3, read_only=True)

    class Meta:
        model = SalesOrderItem
        fields = [
            "id", "product", "product_sku", "product_name", "unit", "quantity", "unit_price",
            "discount_percent", "gross_amount", "discount_amount", "taxable_amount",
            "qty_produced", "qty_dispatched", "qty_invoiced", "qty_remaining",
        ]
        read_only_fields = fields


def _check_items(items):
    products = [i["product"].pk for i in items]
    if len(products) != len(set(products)):
        raise serializers.ValidationError({"items": "Each product can appear only once per order."})


class SalesOrderSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.company_name", read_only=True)
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True)
    customer = serializers.PrimaryKeyRelatedField(queryset=Customer.objects.filter(is_active=True))
    delivery_address = serializers.PrimaryKeyRelatedField(
        queryset=CustomerAddress.objects.all(), allow_null=True, required=False
    )
    items = OrderItemInputSerializer(many=True, write_only=True, required=False)
    lines = OrderLineSerializer(source="items", many=True, read_only=True)

    class Meta:
        model = SalesOrder
        fields = [
            "id", "order_number", "customer", "customer_name", "customer_code", "delivery_address",
            "order_date", "delivery_date", "status", "notes", "subtotal", "discount_total",
            "taxable_total", "confirmed_at", "items", "lines", "created_at", "updated_at",
        ]
        read_only_fields = [
            "order_number", "status", "subtotal", "discount_total", "taxable_total", "confirmed_at",
            "created_at", "updated_at",
        ]

    def validate(self, attrs):
        request_customer = attrs.get("customer", getattr(self.instance, "customer", None))
        address = attrs.get("delivery_address")
        if address is not None and address.customer_id != request_customer.pk:
            raise serializers.ValidationError({"delivery_address": "This address belongs to a different customer."})

        if self.instance is None:
            if not attrs.get("items"):
                raise serializers.ValidationError({"items": "Add at least one product."})
        elif not self.instance.is_editable:
            raise serializers.ValidationError("Only draft orders can be edited.")

        if attrs.get("delivery_date"):
            order_date = attrs.get("order_date") or (self.instance.order_date if self.instance else timezone.localdate())
            if order_date > attrs["delivery_date"]:
                raise serializers.ValidationError({"delivery_date": "Delivery date cannot be before the order date."})
        if "items" in attrs:
            _check_items(attrs["items"])
        return attrs

    @staticmethod
    def _apply_items(order, items):
        lines, totals = price_lines(order.customer, items)
        order.items.all().delete()
        SalesOrderItem.objects.bulk_create([
            SalesOrderItem(order=order, **line) for line in lines
        ])
        for field, value in totals.items():
            setattr(order, field, value)
        order.save(update_fields=list(totals.keys()))

    @transaction.atomic
    def create(self, validated_data):
        items = validated_data.pop("items", [])
        order = SalesOrder.objects.create(**validated_data)
        self._apply_items(order, items)
        return order

    @transaction.atomic
    def update(self, instance, validated_data):
        items = validated_data.pop("items", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if items is not None:
            self._apply_items(instance, items)
        return instance


class OrderPreviewSerializer(serializers.Serializer):
    """Prices and totals for a draft basket. Nothing is saved."""

    customer = serializers.PrimaryKeyRelatedField(queryset=Customer.objects.filter(is_active=True))
    items = OrderItemInputSerializer(many=True)

    def validate(self, attrs):
        _check_items(attrs["items"])
        return attrs
