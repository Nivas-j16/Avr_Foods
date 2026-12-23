from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.raw_materials.models import RawMaterial
from apps.suppliers.models import Supplier

from .models import GoodsReceipt, GoodsReceiptItem, PurchaseOrder, PurchaseOrderItem
from .services import build_lines


class PurchaseItemInputSerializer(serializers.Serializer):
    material = serializers.PrimaryKeyRelatedField(queryset=RawMaterial.objects.filter(is_active=True))
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))
    rate = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0"), required=False)
    discount_percent = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=Decimal("0"), max_value=Decimal("100"), default=Decimal("0")
    )


class PurchaseLineSerializer(serializers.ModelSerializer):
    material_code = serializers.CharField(source="material.code", read_only=True)
    material_name = serializers.CharField(source="material.name", read_only=True)
    pending_qty = serializers.DecimalField(max_digits=12, decimal_places=3, read_only=True)

    class Meta:
        model = PurchaseOrderItem
        fields = [
            "id", "material", "material_code", "material_name", "unit", "quantity", "rate",
            "discount_percent", "gst_percent", "taxable_amount", "gst_amount", "line_total",
            "received_qty", "pending_qty",
        ]
        read_only_fields = fields


class GoodsReceiptLineSerializer(serializers.ModelSerializer):
    material_code = serializers.CharField(source="po_item.material.code", read_only=True)

    class Meta:
        model = GoodsReceiptItem
        fields = ["id", "po_item", "material_code", "quantity"]
        read_only_fields = fields


class GoodsReceiptSerializer(serializers.ModelSerializer):
    lines = GoodsReceiptLineSerializer(many=True, read_only=True)
    received_by_name = serializers.CharField(source="received_by.username", read_only=True, default=None)

    class Meta:
        model = GoodsReceipt
        fields = ["id", "grn_number", "received_date", "notes", "received_by_name", "lines", "created_at"]
        read_only_fields = fields


class ReceiveLineSerializer(serializers.Serializer):
    po_item = serializers.IntegerField()
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))


class ReceiveGoodsSerializer(serializers.Serializer):
    received_date = serializers.DateField(default=timezone.localdate)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    lines = ReceiveLineSerializer(many=True)

    def validate_lines(self, value):
        ids = [l["po_item"] for l in value]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Each item can appear only once per receipt.")
        return value


class PurchaseOrderSerializer(serializers.ModelSerializer):
    supplier = serializers.PrimaryKeyRelatedField(queryset=Supplier.objects.filter(is_active=True))
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    supplier_code = serializers.CharField(source="supplier.code", read_only=True)
    items = PurchaseItemInputSerializer(many=True, write_only=True, required=False)
    lines = PurchaseLineSerializer(source="items", many=True, read_only=True)
    receipts = GoodsReceiptSerializer(many=True, read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = [
            "id", "po_number", "supplier", "supplier_name", "supplier_code", "purchase_date",
            "expected_delivery_date", "status", "notes", "taxable_total", "gst_total", "grand_total",
            "ordered_at", "items", "lines", "receipts", "created_at", "updated_at",
        ]
        read_only_fields = [
            "po_number", "status", "taxable_total", "gst_total", "grand_total", "ordered_at",
            "created_at", "updated_at",
        ]

    def validate(self, attrs):
        if self.instance is None:
            if not attrs.get("items"):
                raise serializers.ValidationError({"items": "Add at least one material."})
        elif not self.instance.is_editable:
            raise serializers.ValidationError("Only draft purchase orders can be edited.")
        if "items" in attrs:
            materials = [i["material"].pk for i in attrs["items"]]
            if len(materials) != len(set(materials)):
                raise serializers.ValidationError({"items": "Each material can appear only once per purchase."})
        return attrs

    @staticmethod
    def _apply_items(po, items):
        lines, totals = build_lines(items)
        po.items.all().delete()
        PurchaseOrderItem.objects.bulk_create([PurchaseOrderItem(purchase_order=po, **line) for line in lines])
        for field, value in totals.items():
            setattr(po, field, value)
        po.save(update_fields=list(totals.keys()))

    @transaction.atomic
    def create(self, validated_data):
        items = validated_data.pop("items", [])
        po = PurchaseOrder.objects.create(**validated_data)
        self._apply_items(po, items)
        return po

    @transaction.atomic
    def update(self, instance, validated_data):
        items = validated_data.pop("items", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if items is not None:
            self._apply_items(instance, items)
        return instance
