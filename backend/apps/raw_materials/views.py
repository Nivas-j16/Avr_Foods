from django_filters import rest_framework as filters
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit_logs.services import log_action
from common.permissions import ModulePermission

from .models import RawMaterial
from .serializers import RawMaterialSerializer


class RawMaterialFilter(filters.FilterSet):
    category = filters.CharFilter()
    is_active = filters.BooleanFilter()

    class Meta:
        model = RawMaterial
        fields = ["category", "is_active", "unit"]


class RawMaterialViewSet(viewsets.ModelViewSet):
    """Raw material and packaging master. Requires the `raw_materials` module."""

    module = "raw_materials"
    serializer_class = RawMaterialSerializer
    permission_classes = [ModulePermission]
    queryset = RawMaterial.objects.order_by("name")
    filterset_class = RawMaterialFilter
    search_fields = ["code", "name"]
    ordering_fields = ["name", "code", "purchase_rate"]
    edit_actions = ("activate", "deactivate")

    def perform_create(self, serializer):
        log_action(self.request.user, "create", serializer.save())

    def perform_update(self, serializer):
        log_action(self.request.user, "update", serializer.save())

    def perform_destroy(self, instance):
        # Kept for history: stock movements and recipes reference materials, so deactivate instead of deleting.
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        log_action(self.request.user, "deactivate", instance)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        return self._set_active(request, True)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        return self._set_active(request, False)

    def _set_active(self, request, active):
        material = self.get_object()
        material.is_active = active
        material.save(update_fields=["is_active"])
        log_action(request.user, "activate" if active else "deactivate", material)
        return Response(self.get_serializer(material).data)
