from rest_framework import serializers

from .models import Supplier


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = [
            "id", "code", "name", "contact_person", "mobile", "email", "gstin", "address",
            "state", "pin_code", "supplied_materials", "payment_terms_days", "is_active",
            "created_at", "updated_at",
        ]
        read_only_fields = ["code", "created_at", "updated_at"]

    def to_internal_value(self, data):
        if hasattr(data, "copy") and isinstance(data.get("gstin"), str):
            data = data.copy()
            data["gstin"] = data["gstin"].strip().upper()
        return super().to_internal_value(data)
