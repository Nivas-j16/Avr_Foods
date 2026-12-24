from django.http import HttpResponse
from django_filters import rest_framework as filters
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.audit_logs.services import log_action
from common.permissions import ModulePermission

from . import services
from .models import CompanySettings, Invoice
from .emailing import pdf_filename, send_invoice_email
from .pdf import render_invoice_pdf
from .serializers import (
    CancelSerializer,
    CompanySettingsSerializer,
    FromOrderSerializer,
    InvoiceSerializer,
    SendInvoiceEmailSerializer,
)


class InvoiceFilter(filters.FilterSet):
    status = filters.CharFilter()
    customer = filters.NumberFilter(field_name="customer_id")
    date_from = filters.DateFilter(field_name="invoice_date", lookup_expr="gte")
    date_to = filters.DateFilter(field_name="invoice_date", lookup_expr="lte")

    class Meta:
        model = Invoice
        fields = ["status", "customer", "date_from", "date_to"]


class InvoiceViewSet(viewsets.ModelViewSet):
    """GST invoices. Requires the `billing` module."""

    module = "billing"
    serializer_class = InvoiceSerializer
    permission_classes = [ModulePermission]
    queryset = Invoice.objects.select_related("customer", "sales_order").prefetch_related("items", "emails__sent_by").order_by("-invoice_date", "-id")
    filterset_class = InvoiceFilter
    search_fields = ["invoice_number", "customer__company_name", "customer__customer_code", "sales_order__order_number"]
    ordering_fields = ["invoice_date", "invoice_number", "grand_total"]
    edit_actions = ("finalize", "cancel", "from_order", "send_email")

    @staticmethod
    def _lines(validated):
        return [dict(l) for l in validated.get("lines", [])]

    def create(self, request, *args, **kwargs):
        serializer = InvoiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        v = serializer.validated_data
        invoice = services.create_invoice(
            customer=v["customer"], sales_order=v.get("sales_order"), invoice_date=v.get("invoice_date"),
            notes=v.get("notes", ""), lines=self._lines(v), delivery_address=v.get("ship_to"), user=request.user,
        )
        log_action(request.user, "create", invoice)
        return Response(InvoiceSerializer(invoice).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        invoice = self.get_object()
        serializer = InvoiceSerializer(invoice, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        v = serializer.validated_data
        invoice = services.update_draft(
            invoice, invoice_date=v.get("invoice_date"), notes=v.get("notes"),
            lines=self._lines(v) if "lines" in v else None, delivery_address=v.get("ship_to"),
        )
        log_action(request.user, "update", invoice)
        return Response(InvoiceSerializer(invoice).data)

    def perform_destroy(self, instance):
        if instance.status != Invoice.Status.DRAFT:
            raise ValidationError("Finalized invoices are never deleted. Cancel them instead.")
        log_action(self.request.user, "delete", instance)
        instance.delete()

    @action(detail=False, methods=["post"], url_path="from-order")
    def from_order(self, request):
        """Draft invoice for the dispatched, not-yet-invoiced quantities of an order."""
        serializer = FromOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invoice = services.create_from_order(serializer.validated_data["sales_order"], request.user)
        log_action(request.user, "create_from_order", invoice)
        return Response(InvoiceSerializer(invoice).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def finalize(self, request, pk=None):
        invoice = services.finalize(self.get_object().pk, request.user)
        log_action(request.user, "finalize", invoice)
        return Response(InvoiceSerializer(invoice).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        serializer = CancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invoice = services.cancel(self.get_object().pk, request.user, reason=serializer.validated_data["reason"])
        log_action(request.user, "cancel", invoice, changes={"reason": invoice.cancel_reason})
        return Response(InvoiceSerializer(invoice).data)

    @extend_schema(responses={(200, "application/pdf"): bytes})
    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        invoice = self.get_object()
        company = CompanySettings.load()
        data = render_invoice_pdf(invoice, company)
        response = HttpResponse(data, content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{pdf_filename(invoice)}"'
        return response

    @extend_schema(request=SendInvoiceEmailSerializer, responses=InvoiceSerializer)
    @action(detail=True, methods=["post"], url_path="email")
    def send_email(self, request, pk=None):
        """Email the finalized invoice PDF. `to` defaults to the customer's email address."""
        invoice = self.get_object()
        serializer = SendInvoiceEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        v = serializer.validated_data
        to = v.get("to") or ([invoice.customer.email] if invoice.customer.email else [])
        sent = send_invoice_email(invoice, to=to, cc=v.get("cc"), message=v.get("message", ""), user=request.user)
        log_action(request.user, "email", invoice, changes={"to": sent.to, "cc": sent.cc})
        return Response(InvoiceSerializer(self.get_object()).data)


class CompanySettingsView(generics.RetrieveUpdateAPIView):
    """Company details, bank details and invoice settings. Requires the `settings` module."""

    module = "settings"
    serializer_class = CompanySettingsSerializer
    permission_classes = [ModulePermission]
    http_method_names = ["get", "patch", "put", "head", "options"]

    def get_object(self):
        return CompanySettings.load()

    def perform_update(self, serializer):
        serializer.save()
        log_action(self.request.user, "update", serializer.instance)
