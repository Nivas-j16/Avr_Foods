from rest_framework import serializers

from .models import Product, ProductCategory, ProductPriceHistory, ProductUnit


class ProductCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductCategory
        fields = ["id", "code", "name", "is_active"]


class ProductUnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductUnit
        fields = ["id", "unit", "conversion_to_base", "is_default"]


class ProductPriceHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductPriceHistory
        fields = [
            "id", "standard_purchase_cost", "standard_selling_price", "gst_percent",
            "effective_from", "changed_by",
        ]
        read_only_fields = fields


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    units = ProductUnitSerializer(many=True, required=False)

    PRICE_FIELDS = ("standard_purchase_cost", "standard_selling_price", "gst_percent")

    class Meta:
        model = Product
        fields = [
            "id", "sku", "name", "hsn_code", "category", "category_name", "description", "image",
            "unit", "standard_purchase_cost", "standard_selling_price", "gst_percent",
            "minimum_stock_level", "shelf_life_days", "storage_instructions", "is_active",
            "units", "created_at", "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def validate_sku(self, value):
        value = value.strip().upper()
        qs = Product.objects.filter(sku__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A product with this code already exists.")
        return value

    def validate(self, attrs):
        for field in ("standard_purchase_cost", "standard_selling_price"):
            if attrs.get(field) is not None and attrs[field] < 0:
                raise serializers.ValidationError({field: "Must be zero or more."})
        units = attrs.get("units")
        if units is not None:
            codes = [u["unit"] for u in units]
            if len(codes) != len(set(codes)):
                raise serializers.ValidationError({"units": "Each unit can be configured only once."})
            if sum(1 for u in units if u.get("is_default")) > 1:
                raise serializers.ValidationError({"units": "Only one default unit is allowed."})
        return attrs

    def _sync_units(self, product, units):
        product.units.all().delete()
        ProductUnit.objects.bulk_create([ProductUnit(product=product, **u) for u in units])

    def create(self, validated_data):
        units = validated_data.pop("units", [])
        product = Product.objects.create(**validated_data)
        self._sync_units(product, units)
        self._record_price(product, changed_by=self._user())
        return product

    def update(self, instance, validated_data):
        units = validated_data.pop("units", None)
        price_before = {f: getattr(instance, f) for f in self.PRICE_FIELDS}
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if units is not None:
            self._sync_units(instance, units)
        if any(price_before[f] != getattr(instance, f) for f in self.PRICE_FIELDS):
            self._record_price(instance, changed_by=self._user())
        return instance

    def _user(self):
        request = self.context.get("request")
        return request.user if request and request.user.is_authenticated else None

    @staticmethod
    def _record_price(product, changed_by):
        ProductPriceHistory.objects.create(
            product=product,
            standard_purchase_cost=product.standard_purchase_cost,
            standard_selling_price=product.standard_selling_price,
            gst_percent=product.gst_percent,
            changed_by=changed_by,
        )
