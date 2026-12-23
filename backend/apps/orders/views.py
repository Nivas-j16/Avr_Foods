from django.db import transaction
from django.utils import timezone
from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.audit_logs.services import log_action
from common.permissions import ModulePermission

from .models import SalesOrder
from .pricing import price_lines
from .serializers import OrderPreviewSerializer, SalesOrderSerializer


class SalesOrderFilter(filters.FilterSet):
    status = filters.CharFilter()
    customer = filters.NumberFilter(field_name="customer_id")
    order_date_from = filters.DateFilter(field_name="order_date", lookup_expr="gte")
    order_date_to = filters.DateFilter(field_name="order_date", lookup_expr="lte")

    class Meta:
        model = SalesOrder
        fields = ["status", "customer", "order_date_from", "order_date_to"]


class SalesOrderViewSet(viewsets.ModelViewSet):
    """Customer orders. Requires the `orders` module."""

    module = "orders"
    serializer_class = SalesOrderSerializer
    permission_classes = [ModulePermission]
    queryset = SalesOrder.objects.select_related("customer").prefetch_related("items__product").order_by("-order_date", "-id")
    filterset_class = SalesOrderFilter
    search_fields = ["order_number", "customer__company_name", "customer__customer_code"]
    ordering_fields = ["order_date", "delivery_date", "taxable_total", "order_number"]
    edit_actions = ("confirm", "cancel")

    def perform_create(self, serializer):
        order = serializer.save(created_by=self.request.user)
        log_action(self.request.user, "create", order)

    def perform_update(self, serializer):
        order = serializer.save()
        log_action(self.request.user, "update", order)

    def perform_destroy(self, instance):
        # Only drafts can be removed. Confirmed orders are cancelled so the history remains.
        if instance.status != SalesOrder.Status.DRAFT:
            raise ValidationError("Only draft orders can be deleted. Cancel the order instead.")
        log_action(self.request.user, "delete", instance)
        instance.delete()

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def confirm(self, request, pk=None):
        order = SalesOrder.objects.select_for_update().get(pk=self.get_object().pk)
        if order.status != SalesOrder.Status.DRAFT:
            raise ValidationError("Only draft orders can be confirmed.")
        if not order.items.exists():
            raise ValidationError("Add at least one product before confirming.")
        order.status = SalesOrder.Status.CONFIRMED
        order.confirmed_at = timezone.now()
        order.save(update_fields=["status", "confirmed_at", "updated_at"])
        log_action(request.user, "confirm", order)
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def cancel(self, request, pk=None):
        order = SalesOrder.objects.select_for_update().get(pk=self.get_object().pk)
        if order.status not in SalesOrder.CANCELLABLE:
            raise ValidationError("This order can no longer be cancelled.")
        if order.dispatches.filter(status__in=["PENDING", "READY"]).exists():
            raise ValidationError("Cancel the pending dispatch for this order first.")
        order.status = SalesOrder.Status.CANCELLED
        order.save(update_fields=["status", "updated_at"])
        log_action(request.user, "cancel", order)
        return Response(self.get_serializer(order).data)

    @action(detail=False, methods=["post"])
    def preview(self, request):
        """Price a basket for a customer before saving the order. Creates nothing."""
        serializer = OrderPreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lines, totals = price_lines(serializer.validated_data["customer"], serializer.validated_data["items"])
        return Response({
            "lines": [
                {
                    "product": line["product"].pk,
                    "product_sku": line["product"].sku,
                    "product_name": line["product"].name,
                    "unit": line["unit"],
                    "quantity": str(line["quantity"]),
                    "unit_price": str(line["unit_price"]),
                    "discount_percent": str(line["discount_percent"]),
                    "gross_amount": str(line["gross_amount"]),
                    "discount_amount": str(line["discount_amount"]),
                    "taxable_amount": str(line["taxable_amount"]),
                }
                for line in lines
            ],
            **{k: str(v) for k, v in totals.items()},
        }, status=status.HTTP_200_OK)
