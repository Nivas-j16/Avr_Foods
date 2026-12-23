from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit_logs.services import log_action
from common.permissions import ModulePermission

from . import export, services
from .models import Employee
from .serializers import EmployeeSerializer, MarkSerializer, MonthSerializer


class EmployeeViewSet(viewsets.ModelViewSet):
    """Employees whose attendance is tracked. Requires the `employees` module."""

    module = "employees"
    serializer_class = EmployeeSerializer
    permission_classes = [ModulePermission]
    queryset = Employee.objects.order_by("name")
    filterset_fields = ["department", "is_active"]
    search_fields = ["employee_code", "name", "phone", "designation"]
    ordering_fields = ["name", "employee_code", "date_of_joining"]
    edit_actions = ("restore",)

    def perform_create(self, serializer):
        log_action(self.request.user, "create", serializer.save())

    def perform_update(self, serializer):
        log_action(self.request.user, "update", serializer.save())

    def destroy(self, request, *args, **kwargs):
        """Deletes an employee with no attendance; archives one with history so past months stay correct."""
        employee = self.get_object()
        if employee.attendance.exists():
            employee.is_active = False
            employee.save(update_fields=["is_active", "updated_at"])
            log_action(request.user, "archive", employee)
            return Response({
                "deleted": False, "archived": True,
                "detail": f"{employee.name} has attendance records, so they were archived instead of deleted. "
                          "Their history stays in past months.",
            })
        log_action(request.user, "delete", employee)
        employee.delete()
        return Response({"deleted": True, "archived": False, "detail": "Employee deleted."})

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        employee = self.get_object()
        employee.is_active = True
        employee.save(update_fields=["is_active", "updated_at"])
        log_action(request.user, "restore", employee)
        return Response(self.get_serializer(employee).data)


def _month(request):
    data = MonthSerializer(data=request.query_params if request.method == "GET" else request.data)
    data.is_valid(raise_exception=True)
    return data.validated_data["year"], data.validated_data["month"]


class AttendanceMonthView(APIView):
    """GET the monthly sheet: every employee, their mark for each day, and a summary."""

    module = "employees"
    permission_classes = [ModulePermission]

    @extend_schema(responses={200: dict})
    def get(self, request):
        year, month = _month(request)
        department = request.query_params.get("department") or None
        return Response(services.month_sheet(year, month, department=department))


class AttendanceMarkView(APIView):
    """POST {date, entries: [{employee, status}]}. A null status clears the mark."""

    module = "employees"
    permission_classes = [ModulePermission]

    @extend_schema(request=MarkSerializer, responses={200: dict})
    def post(self, request):
        data = MarkSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        saved = services.mark(v["date"], [dict(e) for e in v["entries"]], user=request.user)
        return Response({"saved": saved, "date": v["date"].isoformat()})


class AttendanceLockView(APIView):
    """POST locks a month, DELETE unlocks it. Changing a locked month needs the employees edit permission."""

    module = "employees"
    permission_classes = [ModulePermission]

    @extend_schema(request=MonthSerializer, responses={200: dict})
    def post(self, request):
        year, month = _month(request)
        services.lock_month(year, month, request.user)
        log_action(request.user, "lock_attendance", request.user, changes={"year": year, "month": month})
        return Response({"locked": True})

    @extend_schema(request=MonthSerializer, responses={200: dict})
    def delete(self, request):
        year, month = _month(request)
        services.unlock_month(year, month)
        log_action(request.user, "unlock_attendance", request.user, changes={"year": year, "month": month})
        return Response({"locked": False})


class AttendanceExportView(APIView):
    """GET ?year&month&export=xlsx|pdf. The parameter is "export" because DRF reserves "format"."""

    module = "employees"
    permission_classes = [ModulePermission]

    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request):
        year, month = _month(request)
        kind = request.query_params.get("export", "xlsx")
        if kind not in ("xlsx", "pdf"):
            raise ValidationError({"export": "Use xlsx or pdf."})
        sheet = services.month_sheet(year, month, department=request.query_params.get("department") or None)
        if kind == "xlsx":
            data, ctype = export.to_xlsx(sheet), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            data, ctype = export.to_pdf(sheet), "application/pdf"
        response = HttpResponse(data, content_type=ctype, status=status.HTTP_200_OK)
        response["Content-Disposition"] = f'attachment; filename="attendance_{year}-{month:02d}.{kind}"'
        return response
