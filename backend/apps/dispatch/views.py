from django.utils import timezone
from django_filters import rest_framework as filters
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.audit_logs.services import log_action
from common.permissions import ModulePermission

from . import services
from .models import Dispatch
from .serializers import (
    DeliverySerializer,
    DispatchDetailsUpdateSerializer,
    DispatchSerializer,
    FailSerializer,
    ReturnSerializer,
)


class DispatchFilter(filters.FilterSet):
    status = filters.CharFilter()
    customer = filters.NumberFilter(field_name="customer_id")
    sales_order = filters.NumberFilter(field_name="sales_order_id")
    date_from = filters.DateFilter(field_name="dispatch_date", lookup_expr="gte")
    date_to = filters.DateFilter(field_name="dispatch_date", lookup_expr="lte")

    class Meta:
        model = Dispatch
        fields = ["status", "customer", "sales_order", "date_from", "date_to"]


class DispatchViewSet(viewsets.ModelViewSet):
    """Dispatch and delivery. Requires the `dispatch` module."""

    module = "dispatch"
    serializer_class = DispatchSerializer
    permission_classes = [ModulePermission]
    queryset = (
        Dispatch.objects.select_related("customer", "sales_order")
        .prefetch_related("items__product", "items__batch", "items__warehouse")
        .order_by("-dispatch_date", "-id")
    )
    filterset_class = DispatchFilter
    search_fields = ["dispatch_number", "customer__company_name", "vehicle_number", "sales_order__order_number"]
    ordering_fields = ["dispatch_date", "dispatch_number"]
    edit_actions = ("ready", "dispatch_vehicle", "in_transit", "deliver", "fail", "return_goods", "cancel")

    def create(self, request, *args, **kwargs):
        serializer = DispatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        v = serializer.validated_data
        dispatch = services.create_dispatch(
            customer=v["customer"], sales_order=v.get("sales_order"), delivery_address=v.get("delivery_address"),
            dispatch_date=v["dispatch_date"], vehicle_number=v.get("vehicle_number", ""),
            driver_name=v.get("driver_name", ""), driver_contact=v.get("driver_contact", ""),
            lines=[dict(l) for l in v["lines"]], user=request.user,
        )
        log_action(request.user, "create", dispatch)
        return Response(DispatchSerializer(dispatch).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        dispatch = self.get_object()
        if dispatch.status not in Dispatch.RESERVING:
            raise ValidationError("Vehicle and driver details can be changed only before the vehicle leaves.")
        data = DispatchDetailsUpdateSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        for field, value in data.validated_data.items():
            setattr(dispatch, field, value)
        dispatch.save()
        log_action(request.user, "update", dispatch)
        return Response(DispatchSerializer(dispatch).data)

    def perform_destroy(self, instance):
        raise ValidationError("Dispatches are cancelled, not deleted. Use the cancel action.")

    def _respond(self, dispatch, request, name):
        log_action(request.user, name, dispatch)
        dispatch.refresh_from_db()
        return Response(DispatchSerializer(dispatch).data)

    @action(detail=True, methods=["post"])
    def ready(self, request, pk=None):
        return self._respond(services.mark_ready(self.get_object().pk, request.user), request, "dispatch_ready")

    # Named dispatch_vehicle: a method called "dispatch" would override Django's View.dispatch.
    @action(detail=True, methods=["post"], url_path="dispatch")
    def dispatch_vehicle(self, request, pk=None):
        return self._respond(services.dispatch_now(self.get_object().pk, request.user), request, "dispatch_out")

    @action(detail=True, methods=["post"], url_path="in-transit")
    def in_transit(self, request, pk=None):
        return self._respond(services.start_transit(self.get_object().pk, request.user), request, "dispatch_transit")

    @action(detail=True, methods=["post"])
    def deliver(self, request, pk=None):
        data = DeliverySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        dispatch = services.confirm_delivery(self.get_object().pk, request.user,
                                             received_by=data.validated_data["received_by"],
                                             notes=data.validated_data["notes"])
        return self._respond(dispatch, request, "dispatch_delivered")

    @action(detail=True, methods=["post"])
    def fail(self, request, pk=None):
        data = FailSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        dispatch = services.fail_delivery(self.get_object().pk, request.user, reason=data.validated_data["reason"])
        return self._respond(dispatch, request, "dispatch_failed")

    @action(detail=True, methods=["post"], url_path="return")
    def return_goods(self, request, pk=None):
        data = ReturnSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        dispatch = services.mark_returned(self.get_object().pk, request.user, notes=data.validated_data["notes"])
        return self._respond(dispatch, request, "dispatch_returned")

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._respond(services.cancel_dispatch(self.get_object().pk, request.user), request, "dispatch_cancel")

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"])
    def challan(self, request, pk=None):
        """Data for a printable delivery challan."""
        dispatch = self.get_object()
        return Response(services.challan_data(dispatch))
