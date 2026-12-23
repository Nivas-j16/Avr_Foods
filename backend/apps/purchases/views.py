from django.db import transaction
from django.utils import timezone
from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.audit_logs.services import log_action
from common.permissions import ModulePermission

from .models import PurchaseOrder
from .serializers import PurchaseOrderSerializer, GoodsReceiptSerializer, ReceiveGoodsSerializer
from .services import receive_goods


class PurchaseOrderFilter(filters.FilterSet):
    status = filters.CharFilter()
    supplier = filters.NumberFilter(field_name="supplier_id")
    purchase_date_from = filters.DateFilter(field_name="purchase_date", lookup_expr="gte")
    purchase_date_to = filters.DateFilter(field_name="purchase_date", lookup_expr="lte")

    class Meta:
        model = PurchaseOrder
        fields = ["status", "supplier", "purchase_date_from", "purchase_date_to"]


class PurchaseOrderViewSet(viewsets.ModelViewSet):
    """Purchase orders for raw materials and packaging. Requires the `purchases` module."""

    module = "purchases"
    serializer_class = PurchaseOrderSerializer
    permission_classes = [ModulePermission]
    queryset = (
        PurchaseOrder.objects.select_related("supplier")
        .prefetch_related("items__material", "receipts__lines__po_item__material")
        .order_by("-purchase_date", "-id")
    )
    filterset_class = PurchaseOrderFilter
    search_fields = ["po_number", "supplier__name", "supplier__code"]
    ordering_fields = ["purchase_date", "grand_total", "po_number"]
    edit_actions = ("order", "cancel", "receive")

    def perform_create(self, serializer):
        po = serializer.save(created_by=self.request.user)
        log_action(self.request.user, "create", po)

    def perform_update(self, serializer):
        log_action(self.request.user, "update", serializer.save())

    def perform_destroy(self, instance):
        if instance.status != PurchaseOrder.Status.DRAFT:
            raise ValidationError("Only draft purchase orders can be deleted. Cancel the purchase instead.")
        log_action(self.request.user, "delete", instance)
        instance.delete()

    def _locked(self):
        return PurchaseOrder.objects.select_for_update().get(pk=self.get_object().pk)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def order(self, request, pk=None):
        """Send the draft to the supplier (Draft -> Ordered)."""
        po = self._locked()
        if po.status != PurchaseOrder.Status.DRAFT:
            raise ValidationError("Only draft purchase orders can be placed.")
        if not po.items.exists():
            raise ValidationError("Add at least one material before placing the order.")
        po.status = PurchaseOrder.Status.ORDERED
        po.ordered_at = timezone.now()
        po.save(update_fields=["status", "ordered_at", "updated_at"])
        log_action(request.user, "order", po)
        return Response(self.get_serializer(po).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def cancel(self, request, pk=None):
        po = self._locked()
        if po.status not in (PurchaseOrder.Status.DRAFT, PurchaseOrder.Status.ORDERED):
            raise ValidationError("Only purchases with no goods received can be cancelled.")
        po.status = PurchaseOrder.Status.CANCELLED
        po.save(update_fields=["status", "updated_at"])
        log_action(request.user, "cancel", po)
        return Response(self.get_serializer(po).data)

    @action(detail=True, methods=["post"])
    def receive(self, request, pk=None):
        """Record a full or partial delivery. Body: {received_date, notes, lines: [{po_item, quantity}]}."""
        po = self.get_object()
        serializer = ReceiveGoodsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        receipt = receive_goods(
            po.pk,
            request.user,
            data["received_date"],
            data["notes"],
            [{"po_item": l["po_item"], "quantity": l["quantity"]} for l in data["lines"]],
        )
        log_action(request.user, "receive", po, changes={"grn": receipt.grn_number})
        po.refresh_from_db()
        return Response(
            {"receipt": GoodsReceiptSerializer(receipt).data, "purchase_order": self.get_serializer(po).data},
            status=status.HTTP_201_CREATED,
        )
