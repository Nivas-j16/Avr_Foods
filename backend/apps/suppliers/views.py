from django_filters import rest_framework as filters
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit_logs.services import log_action
from common.permissions import ModulePermission

from .models import Supplier
from .serializers import SupplierSerializer


class SupplierFilter(filters.FilterSet):
    is_active = filters.BooleanFilter()

    class Meta:
        model = Supplier
        fields = ["is_active", "state"]


class SupplierViewSet(viewsets.ModelViewSet):
    """Supplier master. Requires the `suppliers` module."""

    module = "suppliers"
    serializer_class = SupplierSerializer
    permission_classes = [ModulePermission]
    queryset = Supplier.objects.order_by("name")
    filterset_class = SupplierFilter
    search_fields = ["code", "name", "contact_person", "mobile", "gstin", "supplied_materials"]
    ordering_fields = ["name", "code", "created_at"]
    edit_actions = ("activate", "deactivate")

    def perform_create(self, serializer):
        log_action(self.request.user, "create", serializer.save())

    def perform_update(self, serializer):
        log_action(self.request.user, "update", serializer.save())

    def perform_destroy(self, instance):
        # Suppliers have purchase history, so they are deactivated instead of deleted.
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
        supplier = self.get_object()
        supplier.is_active = active
        supplier.save(update_fields=["is_active"])
        log_action(request.user, "activate" if active else "deactivate", supplier)
        return Response(self.get_serializer(supplier).data)
