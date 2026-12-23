"""Attendance rules: one mark per employee per day, no future dates, no dates before joining, locked months are read-only."""
import calendar
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Attendance, AttendanceMonthLock, Employee

Status = Attendance.Status


def is_locked(year, month):
    return AttendanceMonthLock.objects.filter(year=year, month=month).exists()


def _check_editable(day):
    if day > timezone.localdate():
        raise ValidationError({"date": "Attendance cannot be marked for a future date."})
    if is_locked(day.year, day.month):
        raise ValidationError({"date": f"{calendar.month_name[day.month]} {day.year} is locked. Unlock it to make changes."})


@transaction.atomic
def mark(day, entries, user=None):
    """
    Record attendance for one day. entries: [{employee, status, check_in, check_out, notes}].
    status None clears the mark. Re-marking a day replaces the earlier mark.
    """
    _check_editable(day)
    saved = 0
    for e in entries:
        employee = e["employee"]
        if day < employee.date_of_joining:
            raise ValidationError({"entries": f"{employee.name} joined on {employee.date_of_joining:%d-%m-%Y}."})
        if e.get("status") in (None, ""):
            Attendance.objects.filter(employee=employee, date=day).delete()
            continue
        Attendance.objects.update_or_create(
            employee=employee, date=day,
            defaults={
                "status": e["status"], "check_in": e.get("check_in"), "check_out": e.get("check_out"),
                "notes": e.get("notes", ""), "marked_by": user,
            },
        )
        saved += 1
    return saved


def _summary(codes):
    counts = {s.value: 0 for s in Status}
    for c in codes:
        counts[c] += 1
    worked = Decimal(counts[Status.PRESENT]) + Decimal(counts[Status.HALF_DAY]) / 2
    return {
        "present": counts[Status.PRESENT], "absent": counts[Status.ABSENT], "half_day": counts[Status.HALF_DAY],
        "leave": counts[Status.LEAVE], "holiday": counts[Status.HOLIDAY], "week_off": counts[Status.WEEK_OFF],
        "worked_days": str(worked), "marked": len(codes),
    }


def month_sheet(year, month, department=None, include_archived=False):
    """Everyone relevant for the month with their marks by day and a summary."""
    days = calendar.monthrange(year, month)[1]
    start, end = date(year, month, 1), date(year, month, days)
    records = Attendance.objects.filter(date__range=(start, end)).select_related("employee")

    employees = Employee.objects.filter(date_of_joining__lte=end)
    if not include_archived:
        # Archived employees still appear for months where they have attendance.
        employees = employees.filter(Q(is_active=True) | Q(attendance__date__range=(start, end))).distinct()
    if department:
        employees = employees.filter(department=department)

    marks = {}
    for r in records:
        marks.setdefault(r.employee_id, {})[r.date.day] = r.status

    rows = []
    for emp in employees.order_by("department", "name"):
        by_day = marks.get(emp.pk, {})
        rows.append({
            "id": emp.pk, "code": emp.employee_code, "name": emp.name, "designation": emp.designation,
            "department": emp.get_department_display(), "is_active": emp.is_active,
            "joined": emp.date_of_joining.isoformat(),
            "days": {str(d): by_day.get(d) for d in range(1, days + 1)},
            "summary": _summary(list(by_day.values())),
        })
    lock = AttendanceMonthLock.objects.filter(year=year, month=month).select_related("locked_by").first()
    locked_by = None
    if lock is not None and lock.locked_by is not None:
        locked_by = lock.locked_by.get_full_name() or lock.locked_by.email or lock.locked_by.username
    return {
        "year": year, "month": month, "month_name": calendar.month_name[month], "days_in_month": days,
        "locked": lock is not None,
        "locked_by": locked_by,
        "today": timezone.localdate().isoformat(),
        "employees": rows,
    }


def lock_month(year, month, user):
    if date(year, month, 1) > timezone.localdate():
        raise ValidationError({"month": "A future month cannot be locked."})
    AttendanceMonthLock.objects.get_or_create(year=year, month=month, defaults={"locked_by": user})


def unlock_month(year, month):
    AttendanceMonthLock.objects.filter(year=year, month=month).delete()
