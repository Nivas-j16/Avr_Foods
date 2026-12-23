from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from apps.raw_materials.models import RawMaterial

from .models import FinishedGoodsStock, RawMaterialStock, StockMovement, Warehouse


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = ["id", "code", "name", "address", "is_default", "is_active"]

    def to_internal_value(self, data):
        if hasattr(data, "copy") and isinstance(data.get("code"), str):
            data = data.copy()
            data["code"] = data["code"].strip().upper()
        return super().to_internal_value(data)


class RawStockSerializer(serializers.ModelSerializer):
    material = serializers.IntegerField(source="raw_material_id", read_only=True)
    code = serializers.CharField(source="raw_material.code", read_only=True)
    name = serializers.CharField(source="raw_material.name", read_only=True)
    category = serializers.CharField(source="raw_material.category", read_only=True)
    unit = serializers.CharField(source="raw_material.unit", read_only=True)
    minimum_stock_level = serializers.DecimalField(source="raw_material.minimum_stock_level", max_digits=12, decimal_places=3, read_only=True)
    purchase_rate = serializers.DecimalField(source="raw_material.purchase_rate", max_digits=12, decimal_places=2, read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    is_low = serializers.SerializerMethodField()
    value = serializers.SerializerMethodField()

    class Meta:
        model = RawMaterialStock
        fields = [
            "id", "material", "code", "name", "category", "unit", "warehouse", "warehouse_code",
            "quantity", "minimum_stock_level", "purchase_rate", "value", "is_low", "updated_at",
        ]

    def get_is_low(self, obj) -> bool:
        return obj.quantity <= obj.raw_material.minimum_stock_level

    def get_value(self, obj) -> str:
        return str((obj.quantity * obj.raw_material.purchase_rate).quantize(Decimal("0.01")))


class FinishedStockSerializer(serializers.ModelSerializer):
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)
    batch = serializers.IntegerField(source="batch_id", read_only=True)
    product = serializers.IntegerField(source="batch.product_id", read_only=True)
    product_sku = serializers.CharField(source="batch.product.sku", read_only=True)
    product_name = serializers.CharField(source="batch.product.name", read_only=True)
    unit = serializers.CharField(source="batch.product.unit", read_only=True)
    manufacturing_date = serializers.DateField(source="batch.manufacturing_date", read_only=True)
    expiry_date = serializers.DateField(source="batch.expiry_date", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    days_to_expiry = serializers.SerializerMethodField()
    value = serializers.SerializerMethodField()

    class Meta:
        model = FinishedGoodsStock
        fields = [
            "id", "batch", "batch_number", "product", "product_sku", "product_name", "unit",
            "warehouse", "warehouse_code", "quantity", "reserved_qty", "available_qty",
            "manufacturing_date", "expiry_date", "days_to_expiry", "value", "updated_at",
        ]

    reserved_qty = serializers.DecimalField(max_digits=14, decimal_places=3, read_only=True)
    available_qty = serializers.DecimalField(source="free_qty", max_digits=14, decimal_places=3, read_only=True)

    def get_days_to_expiry(self, obj) -> int:
        return (obj.batch.expiry_date - timezone.localdate()).days

    def get_value(self, obj) -> str:
        return str((obj.quantity * obj.batch.product.standard_purchase_cost).quantize(Decimal("0.01")))


class MovementSerializer(serializers.ModelSerializer):
    raw_material_code = serializers.CharField(source="raw_material.code", read_only=True, default=None)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True, default=None)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    created_by_name = serializers.CharField(source="created_by.username", read_only=True, default=None)

    class Meta:
        model = StockMovement
        fields = [
            "id", "created_at", "item_kind", "raw_material", "raw_material_code", "batch", "batch_number",
            "warehouse", "warehouse_code", "quantity", "movement_type", "reference", "notes", "created_by_name",
        ]
        read_only_fields = fields


class AdjustmentSerializer(serializers.Serializer):
    ADJUST_TYPES = [
        StockMovement.Type.ADJUSTMENT,
        StockMovement.Type.WASTAGE,
        StockMovement.Type.DAMAGE,
    ]

    item_kind = serializers.ChoiceField(choices=StockMovement.ItemKind.choices)
    raw_material = serializers.PrimaryKeyRelatedField(queryset=RawMaterial.objects.all(), required=False, allow_null=True)
    batch = serializers.IntegerField(required=False, allow_null=True)
    warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.filter(is_active=True))
    quantity = serializers.DecimalField(max_digits=14, decimal_places=3, help_text="Positive adds stock, negative removes it.")
    movement_type = serializers.ChoiceField(choices=[(t.value, t.label) for t in ADJUST_TYPES], default=StockMovement.Type.ADJUSTMENT)
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["quantity"] == 0:
            raise serializers.ValidationError({"quantity": "Enter a quantity other than zero."})
        if attrs["item_kind"] == StockMovement.ItemKind.RAW_MATERIAL and not attrs.get("raw_material"):
            raise serializers.ValidationError({"raw_material": "Choose a raw material."})
        if attrs["item_kind"] == StockMovement.ItemKind.FINISHED_GOODS and not attrs.get("batch"):
            raise serializers.ValidationError({"batch": "Choose a batch."})
        if attrs["movement_type"] in (StockMovement.Type.WASTAGE, StockMovement.Type.DAMAGE) and attrs["quantity"] > 0:
            raise serializers.ValidationError({"quantity": "Wastage and damage must be entered as a negative quantity."})
        return attrs


class TransferSerializer(serializers.Serializer):
    item_kind = serializers.ChoiceField(choices=StockMovement.ItemKind.choices)
    raw_material = serializers.PrimaryKeyRelatedField(queryset=RawMaterial.objects.all(), required=False, allow_null=True)
    batch = serializers.IntegerField(required=False, allow_null=True)
    from_warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.filter(is_active=True))
    to_warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.filter(is_active=True))
    quantity = serializers.DecimalField(max_digits=14, decimal_places=3, min_value=Decimal("0.001"))
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["item_kind"] == StockMovement.ItemKind.RAW_MATERIAL and not attrs.get("raw_material"):
            raise serializers.ValidationError({"raw_material": "Choose a raw material."})
        if attrs["item_kind"] == StockMovement.ItemKind.FINISHED_GOODS and not attrs.get("batch"):
            raise serializers.ValidationError({"batch": "Choose a batch."})
        return attrs

