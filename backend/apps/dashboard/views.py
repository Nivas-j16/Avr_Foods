from datetime import timedelta
from decimal import Decimal

from django.db.models import F, Sum
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.models import Invoice
from apps.customers.models import Customer
from apps.dispatch.models import Dispatch
from apps.inventory import services as stock
from apps.inventory.models import FinishedGoodsStock, RawMaterialStock
from apps.orders.models import SalesOrder
from apps.payments.models import Payment
from apps.products.models import Product
from apps.production.models import ProductionBatch, ProductionPlan
from apps.purchases.models import PurchaseOrder
from common.permissions import ModulePermission


class DashboardSummaryView(APIView):
    """Dashboard counts. Sales and outstanding figures are added in their phases."""

    class SummarySerializer(serializers.Serializer):
        total_customers = serializers.IntegerField()
        active_products = serializers.IntegerField()
        pending_customer_orders = serializers.IntegerField()
        pending_purchases = serializers.IntegerField()
        today_production_qty = serializers.CharField()
        pending_production_plans = serializers.IntegerField()
        raw_material_stock_value = serializers.CharField()
        finished_goods_stock_value = serializers.CharField()
        low_stock_items = serializers.IntegerField()
        expiring_batches = serializers.IntegerField()
        open_dispatches = serializers.IntegerField()
        total_sales = serializers.CharField()
        today_sales = serializers.CharField()
        month_sales = serializers.CharField()
        total_invoices = serializers.IntegerField()
        pending_invoices = serializers.IntegerField()
        outstanding_total = serializers.CharField()
        overdue_total = serializers.CharField()
        collected_this_month = serializers.CharField()

    module = "dashboard"
    permission_classes = [ModulePermission]

    @extend_schema(responses=SummarySerializer)
    def get(self, request):
        today = timezone.localdate()
        soon = today + timedelta(days=7)

        raw = RawMaterialStock.objects.select_related("raw_material").filter(quantity__gt=0)
        raw_value = sum((b.quantity * b.raw_material.purchase_rate for b in raw), Decimal("0"))
        raw_low = sum(1 for b in raw if b.quantity <= b.raw_material.minimum_stock_level)

        fg = FinishedGoodsStock.objects.select_related("batch__product").filter(quantity__gt=0)
        fg_value = sum((b.quantity * b.batch.product.standard_purchase_cost for b in fg), Decimal("0"))
        expiring = fg.filter(batch__expiry_date__lte=soon).count()

        fg_low = 0
        for product in Product.objects.filter(is_active=True, minimum_stock_level__gt=0):
            on_hand = stock.available_batches(product).aggregate(t=Sum("quantity"))["t"] or Decimal("0")
            if on_hand < product.minimum_stock_level:
                fg_low += 1

        today_qty = ProductionBatch.objects.filter(status="COMPLETED", completed_at__date=today).aggregate(t=Sum("actual_qty"))["t"]

        return Response({
            "total_customers": Customer.objects.filter(is_active=True).count(),
            "active_products": Product.objects.filter(is_active=True).count(),
            "pending_customer_orders": SalesOrder.objects.filter(status__in=SalesOrder.OPEN).count(),
            "pending_purchases": PurchaseOrder.objects.filter(status__in=PurchaseOrder.OPEN).count(),
            "today_production_qty": str(today_qty or Decimal("0")),
            "pending_production_plans": ProductionPlan.objects.filter(status__in=["PLANNED", "IN_PROGRESS"]).count(),
            "raw_material_stock_value": str(raw_value.quantize(Decimal("0.01"))),
            "finished_goods_stock_value": str(fg_value.quantize(Decimal("0.01"))),
            "low_stock_items": raw_low + fg_low,
            "expiring_batches": expiring,
            "open_dispatches": Dispatch.objects.filter(status__in=["PENDING", "READY", "DISPATCHED", "IN_TRANSIT"]).count(),
            **self._sales(today),
        })

    @staticmethod
    def _sales(today):
        issued = Invoice.objects.filter(status=Invoice.Status.FINALIZED)
        total = issued.aggregate(t=Sum("grand_total"))["t"] or Decimal("0")
        day = issued.filter(invoice_date=today).aggregate(t=Sum("grand_total"))["t"] or Decimal("0")
        month = issued.filter(invoice_date__year=today.year, invoice_date__month=today.month).aggregate(t=Sum("grand_total"))["t"] or Decimal("0")
        invoiced = issued.aggregate(t=Sum("grand_total"))["t"] or Decimal("0")
        received = Payment.objects.filter(is_void=False).aggregate(t=Sum("payment_amount"))["t"] or Decimal("0")
        overdue = issued.filter(due_date__lt=today).aggregate(t=Sum(F("grand_total") - F("amount_paid")))["t"] or Decimal("0")
        collected = Payment.objects.filter(is_void=False, payment_date__year=today.year, payment_date__month=today.month).aggregate(
            t=Sum("payment_amount"))["t"] or Decimal("0")
        return {
            "outstanding_total": str((invoiced - received).quantize(Decimal("0.01"))),
            "overdue_total": str(max(Decimal("0"), overdue).quantize(Decimal("0.01"))),
            "collected_this_month": str(collected.quantize(Decimal("0.01"))),
            "total_sales": str(total.quantize(Decimal("0.01"))),
            "today_sales": str(day.quantize(Decimal("0.01"))),
            "month_sales": str(month.quantize(Decimal("0.01"))),
            "total_invoices": Invoice.objects.exclude(status=Invoice.Status.DRAFT).count(),
            "pending_invoices": Invoice.objects.filter(status=Invoice.Status.DRAFT).count(),
        }
