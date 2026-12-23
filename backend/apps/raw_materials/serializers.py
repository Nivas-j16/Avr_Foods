from rest_framework import serializers

from .models import RawMaterial


class RawMaterialSerializer(serializers.ModelSerializer):
    class Meta:
        model = RawMaterial
        fields = [
            "id", "code", "name", "category", "unit", "purchase_rate", "gst_percent",
            "minimum_stock_level", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def to_internal_value(self, data):
        if hasattr(data, "copy") and isinstance(data.get("code"), str):
            data = data.copy()
            data["code"] = data["code"].strip().upper()
        return super().to_internal_value(data)

    def validate_code(self, value):
        qs = RawMaterial.objects.filter(code=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A raw material with this code already exists.")
        return value
