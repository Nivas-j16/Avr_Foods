from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django_filters import rest_framework as filters
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit_logs.services import log_action
from common.permissions import ModulePermission

from . import services
from .models import ProductionBatch, ProductionPlan, RecipeItem
from .serializers import (
    BatchCreateSerializer,
    BatchSerializer,
    BatchUpdateSerializer,
    ConsumptionInputSerializer,
    OutputInputSerializer,
    PlanSerializer,
    QualityInputSerializer,
    RecipeItemSerializer,
)


class RecipeViewSet(viewsets.ModelViewSet):
    """Raw materials needed per unit of each product. Requires the `production` module."""

    module = "production"
    serializer_class = RecipeItemSerializer
    permission_classes = [ModulePermission]
    queryset = RecipeItem.objects.select_related("product", "raw_material").order_by("product__name", "raw_material__name")
    filterset_fields = ["product"]
    search_fields = ["product__sku", "raw_material__code", "raw_material__name"]

    def perform_create(self, serializer):
        log_action(self.request.user, "create", serializer.save())

    def perform_update(self, serializer):
        log_action(self.request.user, "update", serializer.save())

    def perform_destroy(self, instance):
        log_action(self.request.user, "delete", instance)
        instance.delete()


class PlanFilter(filters.FilterSet):
    status = filters.CharFilter()
    product = filters.NumberFilter(field_name="product_id")

    class Meta:
        model = ProductionPlan
        fields = ["status", "product", "production_date"]


class PlanViewSet(viewsets.ModelViewSet):
    module = "production"
    serializer_class = PlanSerializer
    permission_classes = [ModulePermission]
    queryset = ProductionPlan.objects.select_related("product", "assigned_to").order_by("-production_date", "-id")
    filterset_class = PlanFilter
    search_fields = ["plan_number", "product__sku", "product__name"]
    edit_actions = ("cancel",)

    def perform_create(self, serializer):
        plan = serializer.save(created_by=self.request.user)
        log_action(self.request.user, "create", plan)

    def perform_update(self, serializer):
        log_action(self.request.user, "update", serializer.save())

    def perform_destroy(self, instance):
        raise ValidationError("Plans are cancelled, not deleted. Use the cancel action.")

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        plan = services.cancel_plan(self.get_object().pk, request.user)
        log_action(request.user, "cancel", plan)
        return Response(self.get_serializer(plan).data)

    @action(detail=True, methods=["get"])
    def requirements(self, request, pk=None):
        """Raw materials needed for this plan and the stock available for them."""
        plan = self.get_object()
        lines = services.requirement_lines(plan.product, plan.planned_qty)
        return Response({
            "planned_qty": str(plan.planned_qty),
            "unit": plan.product.unit,
            "lines": [
                {
                    "raw_material": l["raw_material"].pk,
                    "code": l["raw_material"].code,
                    "name": l["raw_material"].name,
                    "unit": l["raw_material"].unit,
                    "required": str(l["required"]),
                    "available": str(l["available"]),
                    "shortage": str(l["shortage"]),
                }
                for l in lines
            ],
            "can_start": bool(lines) and all(l["shortage"] == 0 for l in lines),
        })


class BatchFilter(filters.FilterSet):
    status = filters.CharFilter()
    product = filters.NumberFilter(field_name="product_id")
    date_from = filters.DateFilter(field_name="manufacturing_date", lookup_expr="gte")
    date_to = filters.DateFilter(field_name="manufacturing_date", lookup_expr="lte")

    class Meta:
        model = ProductionBatch
        fields = ["status", "product", "plan", "date_from", "date_to"]


class BatchViewSet(viewsets.ModelViewSet):
    module = "production"
    permission_classes = [ModulePermission]
    queryset = (
        ProductionBatch.objects.select_related("product", "plan", "qc_by")
        .prefetch_related("consumption__raw_material")
        .order_by("-manufacturing_date", "-id")
    )
    filterset_class = BatchFilter
    search_fields = ["batch_number", "product__sku", "product__name"]
    edit_actions = ("start", "consumption", "output", "quality", "complete", "cancel")

    def get_serializer_class(self):
        if self.action == "create":
            return BatchCreateSerializer
        if self.action in ("update", "partial_update"):
            return BatchUpdateSerializer
        return BatchSerializer

    def create(self, request, *args, **kwargs):
        data = BatchCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        batch = services.create_batch(
            product=v["product"], planned_qty=v["planned_qty"], manufacturing_date=v["manufacturing_date"],
            manufacturing_time=v.get("manufacturing_time"), plan=v.get("plan"), user=request.user, notes=v["notes"],
        )
        log_action(request.user, "create", batch)
        return Response(BatchSerializer(batch).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        batch = self.get_object()
        if batch.status != ProductionBatch.Status.PLANNED:
            raise ValidationError("Only planned batches can be changed.")
        data = BatchUpdateSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        for field, value in data.validated_data.items():
            setattr(batch, field, value)
        if "manufacturing_date" in data.validated_data:
            batch.expiry_date = batch.manufacturing_date + timedelta(days=batch.product.shelf_life_days)
        batch.save()
        log_action(request.user, "update", batch)
        return Response(BatchSerializer(batch).data)

    def perform_destroy(self, instance):
        raise ValidationError("Batches are cancelled, not deleted. Use the cancel action.")

    def _respond(self, batch, request, action_name):
        log_action(request.user, action_name, batch)
        batch.refresh_from_db()
        return Response(BatchSerializer(batch).data)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        batch = services.start_batch(self.get_object().pk, request.user)
        return self._respond(batch, request, "start_batch")

    @action(detail=True, methods=["post"])
    def consumption(self, request, pk=None):
        data = ConsumptionInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        batch = services.record_consumption(self.get_object().pk, request.user, data.validated_data["lines"])
        return self._respond(batch, request, "record_consumption")

    @action(detail=True, methods=["post"])
    def output(self, request, pk=None):
        data = OutputInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        batch = services.record_output(self.get_object().pk, request.user, v["actual_qty"], v["wastage_qty"], v["notes"])
        return self._respond(batch, request, "record_output")

    @action(detail=True, methods=["post"])
    def quality(self, request, pk=None):
        data = QualityInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        batch = services.quality_check(self.get_object().pk, request.user, data.validated_data["passed"], data.validated_data["notes"])
        return self._respond(batch, request, "quality_check")

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        batch = services.complete_batch(self.get_object().pk, request.user)
        return self._respond(batch, request, "complete_batch")

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        batch = services.cancel_batch(self.get_object().pk, request.user)
        return self._respond(batch, request, "cancel_batch")


class ProductionSummaryView(APIView):
    module = "production"
    permission_classes = [ModulePermission]

    @extend_schema(responses={200: dict})
    def get(self, request):
        today = timezone.localdate()
        completed_today = ProductionBatch.objects.filter(status="COMPLETED", completed_at__date=today)
        return Response({
            "today_completed_batches": completed_today.count(),
            "today_output_qty": str(completed_today.aggregate(t=Sum("actual_qty"))["t"] or Decimal("0")),
            "planned_batches_today": ProductionBatch.objects.filter(manufacturing_date=today).exclude(status="CANCELLED").count(),
            "in_progress": ProductionBatch.objects.filter(status="IN_PROGRESS").count(),
            "in_quality_check": ProductionBatch.objects.filter(status="QUALITY_CHECK").count(),
            "pending_plans": ProductionPlan.objects.filter(status__in=["PLANNED", "IN_PROGRESS"]).count(),
        })

