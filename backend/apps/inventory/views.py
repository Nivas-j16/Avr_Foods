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
from apps.products.models import Product
from apps.production.models import ProductionBatch
from common.permissions import ModulePermission

from . import services
from .models import FinishedGoodsStock, RawMaterialStock, StockMovement, Warehouse
from .serializers import (
    AdjustmentSerializer,
    FinishedStockSerializer,
    MovementSerializer,
    RawStockSerializer,
    TransferSerializer,
    WarehouseSerializer,
)

EXPIRY_WARNING_DAYS = 7


class WarehouseViewSet(viewsets.ModelViewSet):
    module = "inventory"
    serializer_class = WarehouseSerializer
    permission_classes = [ModulePermission]
    queryset = Warehouse.objects.order_by("code")
    pagination_class = None

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])


class RawStockViewSet(viewsets.ReadOnlyModelViewSet):
    """Raw material balances per warehouse."""

    module = "inventory"
    serializer_class = RawStockSerializer
    permission_classes = [ModulePermission]
    queryset = RawMaterialStock.objects.select_related("raw_material", "warehouse").order_by("raw_material__name")
    search_fields = ["raw_material__code", "raw_material__name"]
    filterset_fields = ["warehouse"]


class FinishedStockViewSet(viewsets.ReadOnlyModelViewSet):
    """Finished goods by batch, in FEFO order (earliest expiry first)."""

    module = "inventory"
    serializer_class = FinishedStockSerializer
    permission_classes = [ModulePermission]
    queryset = FinishedGoodsStock.objects.select_related("batch__product", "warehouse").order_by("batch__expiry_date", "id")
    search_fields = ["batch__batch_number", "batch__product__sku", "batch__product__name"]
    filterset_fields = ["warehouse"]


class MovementFilter(filters.FilterSet):
    date_from = filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    date_to = filters.DateFilter(field_name="created_at", lookup_expr="date__lte")

    class Meta:
        model = StockMovement
        fields = ["item_kind", "movement_type", "raw_material", "batch", "warehouse", "date_from", "date_to"]


class MovementViewSet(viewsets.ReadOnlyModelViewSet):
    """Stock ledger. Also serves as consumption history when filtered by raw material."""

    module = "inventory"
    serializer_class = MovementSerializer
    permission_classes = [ModulePermission]
    queryset = StockMovement.objects.select_related("raw_material", "batch", "warehouse", "created_by")
    filterset_class = MovementFilter
    search_fields = ["reference", "notes"]


class AdjustView(APIView):
    """Stock adjustment, wastage or damage recording."""

    module = "inventory"
    permission_classes = [ModulePermission]

    @extend_schema(request=AdjustmentSerializer, responses={201: dict})
    def post(self, request):
        data = AdjustmentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        with transaction.atomic():
            if v["item_kind"] == StockMovement.ItemKind.RAW_MATERIAL:
                services.move_raw(v["raw_material"], v["warehouse"], v["quantity"], v["movement_type"],
                                  user=request.user, notes=v["notes"], reference="ADJ")
            else:
                batch = ProductionBatch.objects.filter(pk=v["batch"]).first()
                if batch is None:
                    raise ValidationError({"batch": "Batch not found."})
                services.move_fg(batch, v["warehouse"], v["quantity"], v["movement_type"],
                                 user=request.user, notes=v["notes"])
            log_action(request.user, "stock_adjust", v["warehouse"], changes={
                "item_kind": v["item_kind"], "quantity": str(v["quantity"]), "type": v["movement_type"],
            })
        return Response({"detail": "Stock updated."}, status=status.HTTP_201_CREATED)


class TransferView(APIView):
    module = "inventory"
    permission_classes = [ModulePermission]

    @extend_schema(request=TransferSerializer, responses={201: dict})
    def post(self, request):
        data = TransferSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        item = v["raw_material"] if v["item_kind"] == StockMovement.ItemKind.RAW_MATERIAL else ProductionBatch.objects.filter(pk=v["batch"]).first()
        if item is None:
            raise ValidationError({"batch": "Batch not found."})
        reference = services.transfer(
            item_kind=v["item_kind"], item=item, from_warehouse=v["from_warehouse"],
            to_warehouse=v["to_warehouse"], quantity=v["quantity"], user=request.user, notes=v["notes"],
        )
        return Response({"detail": "Transfer recorded.", "reference": reference}, status=status.HTTP_201_CREATED)


class SummaryView(APIView):
    """Stock valuation and alerts."""

    module = "inventory"
    permission_classes = [ModulePermission]

    @extend_schema(responses={200: dict})
    def get(self, request):
        today = timezone.localdate()
        soon = today + timedelta(days=EXPIRY_WARNING_DAYS)

        raw = RawMaterialStock.objects.select_related("raw_material", "warehouse").filter(quantity__gt=0)
        raw_value = sum((b.quantity * b.raw_material.purchase_rate for b in raw), Decimal("0"))
        low_raw = [RawStockSerializer(b).data for b in raw if b.quantity <= b.raw_material.minimum_stock_level]

        fg = FinishedGoodsStock.objects.select_related("batch__product", "warehouse").filter(quantity__gt=0)
        fg_value = sum((b.quantity * b.batch.product.standard_purchase_cost for b in fg), Decimal("0"))
        expiring = [FinishedStockSerializer(b).data for b in fg if b.batch.expiry_date <= soon]

        # Finished goods are low when total unexpired stock of a product is below its minimum.
        low_fg = []
        for product in Product.objects.filter(is_active=True, minimum_stock_level__gt=0):
            on_hand = services.available_batches(product).aggregate(t=Sum("quantity"))["t"] or Decimal("0")
            if on_hand < product.minimum_stock_level:
                low_fg.append({
                    "product": product.pk, "product_sku": product.sku, "product_name": product.name,
                    "unit": product.unit, "on_hand": str(on_hand), "minimum": str(product.minimum_stock_level),
                })

        return Response({
            "raw_material_value": str(raw_value.quantize(Decimal("0.01"))),
            "finished_goods_value": str(fg_value.quantize(Decimal("0.01"))),
            "expiry_warning_days": EXPIRY_WARNING_DAYS,
            "low_raw_materials": low_raw,
            "low_finished_goods": low_fg,
            "expiring_batches": expiring,
        })

