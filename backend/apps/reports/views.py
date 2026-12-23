from types import SimpleNamespace

from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.customers.models import Customer
from apps.products.models import Product
from apps.suppliers.models import Supplier
from common.permissions import ModulePermission
from common.utils import parse_iso_date

from . import export
from .builders import CATALOGUE

REPORTS = {key: (label, fn, params) for _, _, items in CATALOGUE for key, label, fn, params in items}
GROUPS = [(gkey, glabel, [{"key": k, "label": lbl, "params": params} for k, lbl, _, params in items])
          for gkey, glabel, items in CATALOGUE]
CONTENT_TYPES = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


def _parse_date(request, name, default):
    raw = request.query_params.get(name)
    if not raw:
        return default
    parsed = parse_iso_date(raw)
    if parsed is None:
        raise ValidationError({name: "Use the format YYYY-MM-DD."})
    return parsed


def _lookup(request, name, model):
    raw = request.query_params.get(name)
    if not raw:
        return None
    obj = model.objects.filter(pk=raw).first()
    if obj is None:
        raise ValidationError({name: "Not found."})
    return obj


class ReportCatalogView(APIView):
    module = "reports"
    permission_classes = [ModulePermission]

    @extend_schema(responses={200: dict})
    def get(self, request):
        return Response([{"key": k, "label": l, "reports": r} for k, l, r in GROUPS])


class ReportView(APIView):
    """
    One report. Query params: date_from, date_to (YYYY-MM-DD), customer, supplier, product (ids),
    group (day|week|month), days (for expiry), export (json|xlsx|pdf).
    The parameter is "export", not "format": DRF reserves "format" for renderer selection.
    """

    module = "reports"
    permission_classes = [ModulePermission]

    @extend_schema(
        parameters=[
            OpenApiParameter("date_from", str), OpenApiParameter("date_to", str),
            OpenApiParameter("customer", int), OpenApiParameter("supplier", int), OpenApiParameter("product", int),
            OpenApiParameter("group", str), OpenApiParameter("days", int), OpenApiParameter("export", str),
        ],
        responses={200: dict},
    )
    def get(self, request, key):
        if key not in REPORTS:
            raise ValidationError({"report": "Unknown report."})
        label, builder, _params = REPORTS[key]

        today = timezone.localdate()
        date_from = _parse_date(request, "date_from", today.replace(day=1))
        date_to = _parse_date(request, "date_to", today)
        if date_from > date_to:
            raise ValidationError({"date_from": "The start date is after the end date."})
        group = request.query_params.get("group", "month")
        if group not in ("day", "week", "month"):
            raise ValidationError({"group": "Use day, week or month."})
        try:
            days = int(request.query_params.get("days", 30))
        except ValueError:
            raise ValidationError({"days": "Enter a whole number of days."})

        params = SimpleNamespace(
            date_from=date_from, date_to=date_to, group=group, days=days,
            customer=_lookup(request, "customer", Customer), supplier=_lookup(request, "supplier", Supplier),
            product=_lookup(request, "product", Product),
        )
        try:
            columns, rows = builder(params)
        except ValueError as exc:
            raise ValidationError({"report": str(exc)})

        totals = export.totals_for(columns, rows)
        filters = self._filters_text(key, params)
        output = request.query_params.get("export", "json")
        if output == "json":
            return Response(export.to_json(label, filters, columns, rows, totals))
        if output not in ("xlsx", "pdf"):
            raise ValidationError({"export": "Use json, xlsx or pdf."})
        render = export.to_xlsx if output == "xlsx" else export.to_pdf
        data = render(label, filters, columns, rows, totals)
        stamp = f"{key}_{date_from:%Y%m%d}-{date_to:%Y%m%d}"
        response = HttpResponse(data, content_type=CONTENT_TYPES[output])
        response["Content-Disposition"] = f'attachment; filename="{stamp}.{output}"'
        return response

    @staticmethod
    def _filters_text(key, params):
        parts = []
        if key not in ("inventory-raw", "inventory-finished", "inventory-batches", "inventory-valuation", "purchase-pending"):
            parts.append(f"Period {params.date_from:%d-%m-%Y} to {params.date_to:%d-%m-%Y}")
        if params.customer:
            parts.append(f"Customer: {params.customer.company_name}")
        if params.supplier:
            parts.append(f"Supplier: {params.supplier.name}")
        if params.product:
            parts.append(f"Product: {params.product.name}")
        if key == "inventory-expiry":
            parts.append(f"Expiring within {params.days} days or already expired")
        return " · ".join(parts)
