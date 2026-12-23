from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers

from apps.products.models import Product
from apps.raw_materials.models import RawMaterial
from apps.users.models import User

from .models import BatchConsumption, ProductionBatch, ProductionPlan, RecipeItem

POSITIVE = dict(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))


class RecipeItemSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_unit = serializers.CharField(source="product.unit", read_only=True)
    raw_material_code = serializers.CharField(source="raw_material.code", read_only=True)
    raw_material_name = serializers.CharField(source="raw_material.name", read_only=True)
    raw_material_unit = serializers.CharField(source="raw_material.unit", read_only=True)
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.filter(is_active=True))
    raw_material = serializers.PrimaryKeyRelatedField(queryset=RawMaterial.objects.filter(is_active=True))

    class Meta:
        model = RecipeItem
        fields = [
            "id", "product", "product_sku", "product_unit", "raw_material", "raw_material_code",
            "raw_material_name", "raw_material_unit", "quantity_per_unit",
        ]

    def validate_quantity_per_unit(self, value):
        if value <= 0:
            raise serializers.ValidationError("Quantity must be greater than zero.")
        return value

    def validate(self, attrs):
        product = attrs.get("product", getattr(self.instance, "product", None))
        material = attrs.get("raw_material", getattr(self.instance, "raw_material", None))
        qs = RecipeItem.objects.filter(product=product, raw_material=material)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This material is already in the recipe.")
        return attrs


class PlanSerializer(serializers.ModelSerializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.filter(is_active=True))
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    unit = serializers.CharField(source="product.unit", read_only=True)
    assigned_to = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(is_active=True), allow_null=True, required=False)
    assigned_to_name = serializers.CharField(source="assigned_to.username", read_only=True, default=None)
    batch_count = serializers.SerializerMethodField()
    completed_qty = serializers.SerializerMethodField()

    class Meta:
        model = ProductionPlan
        fields = [
            "id", "plan_number", "product", "product_sku", "product_name", "unit", "planned_qty",
            "production_date", "expected_completion_date", "assigned_to", "assigned_to_name", "status",
            "notes", "batch_count", "completed_qty", "created_at", "updated_at",
        ]
        read_only_fields = ["plan_number", "status", "created_at", "updated_at"]

    def get_batch_count(self, obj) -> int:
        return obj.batches.exclude(status="CANCELLED").count()

    def get_completed_qty(self, obj) -> str:
        total = obj.batches.filter(status="COMPLETED").aggregate(t=Sum("actual_qty"))["t"]
        return str(total or Decimal("0"))

    def validate(self, attrs):
        if self.instance is not None and self.instance.status != ProductionPlan.Status.PLANNED:
            raise serializers.ValidationError("Only planned production can be edited.")
        if attrs.get("planned_qty", Decimal("1")) <= 0:
            raise serializers.ValidationError({"planned_qty": "Planned quantity must be greater than zero."})
        return attrs


class ConsumptionLineSerializer(serializers.ModelSerializer):
    raw_material_code = serializers.CharField(source="raw_material.code", read_only=True)
    raw_material_name = serializers.CharField(source="raw_material.name", read_only=True)
    unit = serializers.CharField(source="raw_material.unit", read_only=True)

    class Meta:
        model = BatchConsumption
        fields = ["id", "raw_material", "raw_material_code", "raw_material_name", "unit", "planned_qty", "actual_qty"]
        read_only_fields = fields


class BatchSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    unit = serializers.CharField(source="product.unit", read_only=True)
    plan_number = serializers.CharField(source="plan.plan_number", read_only=True, default=None)
    consumption = ConsumptionLineSerializer(many=True, read_only=True)
    qc_by_name = serializers.CharField(source="qc_by.username", read_only=True, default=None)
    days_to_expiry = serializers.SerializerMethodField()

    class Meta:
        model = ProductionBatch
        fields = [
            "id", "batch_number", "plan", "plan_number", "product", "product_sku", "product_name", "unit",
            "manufacturing_date", "manufacturing_time", "expiry_date", "days_to_expiry", "planned_qty",
            "actual_qty", "wastage_qty", "status", "qc_status", "qc_notes", "qc_by_name", "qc_at",
            "consumption_posted", "notes", "started_at", "completed_at", "consumption",
            "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_days_to_expiry(self, obj) -> int:
        return (obj.expiry_date - timezone.localdate()).days


class BatchCreateSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.filter(is_active=True))
    plan = serializers.PrimaryKeyRelatedField(
        queryset=ProductionPlan.objects.filter(status__in=["PLANNED", "IN_PROGRESS"]), required=False, allow_null=True
    )
    planned_qty = serializers.DecimalField(**POSITIVE)
    manufacturing_date = serializers.DateField(default=timezone.localdate)
    manufacturing_time = serializers.TimeField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class BatchUpdateSerializer(serializers.Serializer):
    planned_qty = serializers.DecimalField(**POSITIVE, required=False)
    manufacturing_date = serializers.DateField(required=False)
    manufacturing_time = serializers.TimeField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)


class ConsumptionInputSerializer(serializers.Serializer):
    lines = serializers.ListField(child=serializers.DictField(), required=False, default=list)

    def validate_lines(self, value):
        cleaned = []
        for line in value:
            material = RawMaterial.objects.filter(pk=line.get("raw_material")).first()
            if material is None:
                raise serializers.ValidationError("Unknown raw material.")
            try:
                qty = Decimal(str(line.get("actual_qty")))
            except Exception:
                raise serializers.ValidationError("Enter a valid actual quantity.")
            cleaned.append({"raw_material": material, "actual_qty": qty})
        return cleaned


class OutputInputSerializer(serializers.Serializer):
    actual_qty = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))
    wastage_qty = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0"), default=Decimal("0"))
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class QualityInputSerializer(serializers.Serializer):
    passed = serializers.BooleanField()
    notes = serializers.CharField(required=False, allow_blank=True, default="")

