from django.db import transaction
from django_filters import rest_framework as filters
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit_logs.services import log_action
from apps.customers.models import Customer
from apps.suppliers.models import Supplier
from common.permissions import ModulePermission
from common.utils import parse_iso_date

from . import services
from .models import Payment, SupplierPayment
from .serializers import (
    AllocateSerializer,
    PaymentCreateSerializer,
    PaymentSerializer,
    SupplierPaymentSerializer,
    VoidSerializer,
)


def _date(request, name):
    value = request.query_params.get(name)
    if not value:
        return None
    parsed = parse_iso_date(value)
    if parsed is None:
        raise ValidationError({name: "Use the format YYYY-MM-DD."})
    return parsed


class PaymentFilter(filters.FilterSet):
    customer = filters.NumberFilter(field_name="customer_id")
    payment_method = filters.CharFilter()
    date_from = filters.DateFilter(field_name="payment_date", lookup_expr="gte")
    date_to = filters.DateFilter(field_name="payment_date", lookup_expr="lte")

    class Meta:
        model = Payment
        fields = ["customer", "payment_method", "is_void", "date_from", "date_to"]


class PaymentViewSet(viewsets.ModelViewSet):
    """Manually recorded customer payments. Requires the `payments` module."""

    module = "payments"
    permission_classes = [ModulePermission]
    http_method_names = ["get", "post", "head", "options"]
    queryset = Payment.objects.select_related("customer", "recorded_by").prefetch_related("allocations__invoice").order_by("-payment_date", "-id")
    filterset_class = PaymentFilter
    search_fields = ["payment_number", "reference_number", "customer__company_name"]
    ordering_fields = ["payment_date", "payment_amount"]
    edit_actions = ("allocate", "auto_allocate", "void")

    def get_serializer_class(self):
        return PaymentCreateSerializer if self.action == "create" else PaymentSerializer

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        data = PaymentCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        payment = services.record_payment(
            customer=v["customer"], payment_date=v["payment_date"], amount=v["payment_amount"],
            method=v["payment_method"], reference=v.get("reference_number", ""), notes=v.get("notes", ""),
            allocations=v.get("allocations", []), user=request.user,
        )
        log_action(request.user, "record_payment", payment, changes={"amount": str(payment.payment_amount)})
        payment.refresh_from_db()
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)

    def _respond(self, payment, request, name):
        log_action(request.user, name, payment)
        payment = Payment.objects.prefetch_related("allocations__invoice").get(pk=payment.pk)
        return Response(PaymentSerializer(payment).data)

    @action(detail=True, methods=["post"])
    def allocate(self, request, pk=None):
        data = AllocateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        payment = services.allocate_existing(self.get_object().pk, data.validated_data["invoice"].pk, data.validated_data["amount"])
        return self._respond(payment, request, "allocate_payment")

    @action(detail=True, methods=["post"], url_path="auto-allocate")
    def auto_allocate(self, request, pk=None):
        pk_value = self.get_object().pk
        applied = services.auto_allocate(pk_value)
        payment = Payment.objects.get(pk=pk_value)
        log_action(request.user, "auto_allocate_payment", payment)
        return Response({"applied": applied, "payment": PaymentSerializer(payment).data})

    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        data = VoidSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        payment = services.void_payment(self.get_object().pk, request.user, data.validated_data["reason"])
        return self._respond(payment, request, "void_payment")


class CustomerLedgerView(APIView):
    """Statement of account for one customer: invoices (debits), payments (credits), running balance."""

    module = "payments"
    permission_classes = [ModulePermission]

    @extend_schema(responses={200: dict})
    def get(self, request):
        customer_id = request.query_params.get("customer")
        if not customer_id:
            raise ValidationError({"customer": "Choose a customer."})
        customer = Customer.objects.filter(pk=customer_id).first()
        if customer is None:
            raise ValidationError({"customer": "Customer not found."})
        ledger = services.customer_ledger(customer, _date(request, "date_from"), _date(request, "date_to"))
        return Response({
            "customer": {"id": customer.pk, "name": customer.company_name, "code": customer.customer_code},
            "opening": str(ledger["opening"]),
            "closing": str(ledger["closing"]),
            "outstanding": str(services.customer_outstanding(customer)),
            "rows": [
                {**r, "date": str(r["date"]), "debit": str(r["debit"]), "credit": str(r["credit"]), "balance": str(r["balance"])}
                for r in ledger["rows"]
            ],
        })


class SupplierPaymentViewSet(viewsets.ModelViewSet):
    module = "payments"
    serializer_class = SupplierPaymentSerializer
    permission_classes = [ModulePermission]
    http_method_names = ["get", "post", "head", "options"]
    queryset = SupplierPayment.objects.select_related("supplier", "recorded_by").order_by("-payment_date", "-id")
    filterset_fields = ["supplier", "is_void"]
    search_fields = ["payment_number", "reference_number", "supplier__name"]
    edit_actions = ("void",)

    def perform_create(self, serializer):
        v = serializer.validated_data
        payment = services.record_supplier_payment(
            supplier=v["supplier"], payment_date=v["payment_date"], amount=v["payment_amount"],
            method=v["payment_method"], reference=v.get("reference_number", ""), notes=v.get("notes", ""),
            user=self.request.user,
        )
        serializer.instance = payment
        log_action(self.request.user, "record_supplier_payment", payment)

    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        data = VoidSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        payment = services.void_supplier_payment(self.get_object().pk, request.user, data.validated_data["reason"])
        log_action(request.user, "void_supplier_payment", payment)
        return Response(SupplierPaymentSerializer(payment).data)


class SupplierBalanceView(APIView):
    """What is owed to a supplier, and the ledger of receipts and payments."""

    module = "payments"
    permission_classes = [ModulePermission]

    @extend_schema(responses={200: dict})
    def get(self, request):
        supplier_id = request.query_params.get("supplier")
        supplier = Supplier.objects.filter(pk=supplier_id).first() if supplier_id else None
        if supplier is None:
            raise ValidationError({"supplier": "Choose a supplier."})
        balance = services.supplier_payable(supplier)
        ledger = services.supplier_ledger(supplier, _date(request, "date_from"), _date(request, "date_to"))
        return Response({
            "supplier": {"id": supplier.pk, "name": supplier.name, "code": supplier.code},
            "payable": str(balance["payable"]),
            "paid": str(balance["paid"]),
            "balance": str(balance["balance"]),
            "opening": str(ledger["opening"]),
            "closing": str(ledger["closing"]),
            "rows": [
                {**r, "date": str(r["date"]), "debit": str(r["debit"]), "credit": str(r["credit"]), "balance": str(r["balance"])}
                for r in ledger["rows"]
            ],
        })
