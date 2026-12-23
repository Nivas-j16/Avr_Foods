from decimal import Decimal

from rest_framework import serializers

from apps.products.models import Product

from .models import Customer, CustomerAddress, CustomerPriceList


class CustomerAddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerAddress
        fields = ["id", "label", "address", "state", "pin_code", "is_default_delivery"]


class CustomerPriceSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    standard_price = serializers.DecimalField(
        source="product.standard_selling_price", max_digits=12, decimal_places=2, read_only=True
    )

    class Meta:
        model = CustomerPriceList
        fields = ["id", "product", "product_sku", "product_name", "standard_price", "price"]

    def validate_price(self, value):
        if value < 0:
            raise serializers.ValidationError("Price must be zero or more.")
        return value


class CustomerSerializer(serializers.ModelSerializer):
    addresses = CustomerAddressSerializer(many=True, required=False)

    class Meta:
        model = Customer
        fields = [
            "id", "customer_code", "company_name", "customer_type", "contact_person", "mobile",
            "email", "gstin", "state", "pin_code", "billing_address", "credit_limit",
            "payment_terms_days", "is_active", "addresses", "created_at", "updated_at",
        ]
        read_only_fields = ["customer_code", "created_at", "updated_at"]

    def to_internal_value(self, data):
        # Normalise GSTIN before field validators run, so "33abc..." is accepted as "33ABC...".
        if hasattr(data, "copy") and isinstance(data.get("gstin"), str):
            data = data.copy()
            data["gstin"] = data["gstin"].strip().upper()
        return super().to_internal_value(data)

    def validate(self, attrs):
        if attrs.get("credit_limit") is not None and attrs["credit_limit"] < 0:
            raise serializers.ValidationError({"credit_limit": "Must be zero or more."})
        return attrs

    def _sync_addresses(self, customer, addresses):
        customer.addresses.all().delete()
        for addr in addresses:
            CustomerAddress.objects.create(customer=customer, **addr)

    def create(self, validated_data):
        addresses = validated_data.pop("addresses", [])
        customer = Customer.objects.create(**validated_data)
        self._sync_addresses(customer, addresses)
        return customer

    def update(self, instance, validated_data):
        addresses = validated_data.pop("addresses", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if addresses is not None:
            self._sync_addresses(instance, addresses)
        return instance


class CustomerPriceListSerializer(serializers.Serializer):
    """Bulk replace of a customer's price list: [{product, price}, ...]."""

    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0"))
